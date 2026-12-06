"""Linux native reader supervisor and optional Landlock defense layer."""
import ctypes
import errno
import os
import platform
import resource
import select
import signal
import subprocess
import sys

SYSCALLS = {'x86_64': (444, 445, 446), 'aarch64': (444, 445, 446), 'armv7l': (444, 445, 446)}


def landlock_abi():
    if sys.platform != 'linux' or platform.machine() not in SYSCALLS:
        return 0
    libc = ctypes.CDLL(None, use_errno=True)
    return max(0, libc.syscall(SYSCALLS[platform.machine()][0], 0, 0, 1))


class Ruleset(ctypes.Structure):
    _fields_ = [('fs', ctypes.c_uint64), ('net', ctypes.c_uint64)]


class PathRule(ctypes.Structure):
    _pack_ = 1
    _fields_ = [('access', ctypes.c_uint64), ('fd', ctypes.c_int32)]


class NetRule(ctypes.Structure):
    _fields_ = [('access', ctypes.c_uint64), ('port', ctypes.c_uint64)]


def restrict(executable, archive_fd, port):
    abi = landlock_abi()
    if abi < 4:
        raise OSError(errno.ENOTSUP, 'Landlock ABI 4 required')
    create, add, enter = SYSCALLS[platform.machine()]
    libc = ctypes.CDLL(None, use_errno=True)
    # ABI 3 handles truncate; ABI 4 adds TCP bind/connect; ABI 5 device ioctl.
    attrs = Ruleset((1 << (16 if abi >= 5 else 15)) - 1, 3)

    def call(number, *args):
        result = libc.syscall(number, *args)
        if result < 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        return result

    rules = call(create, ctypes.byref(attrs), ctypes.sizeof(attrs), 0)
    try:
        def allow_fd(fd, access):
            rule = PathRule(access, fd)
            call(add, rules, 1, ctypes.byref(rule), 0)

        # Standard runtime binaries/libraries, no general home or /etc access.
        # Private state must be outside these permitted system directories.
        for path in ('/usr', '/bin', '/lib', '/lib64', '/lib32', '/etc/ld.so.cache',
                     '/etc/localtime', '/dev/null', '/dev/urandom', '/dev/random', executable):
            if not os.path.exists(path):
                continue
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                allow_fd(fd, 13 if os.path.isdir(path) else (5 if path == executable else 4))
            finally:
                os.close(fd)
        allow_fd(archive_fd, 4)
        net = NetRule(1, port)  # bind this TCP port; deny outbound TCP connect
        call(add, rules, 2, ctypes.byref(net), 0)
        call(enter, rules, 0)
    finally:
        os.close(rules)


def child(argv):
    mode, archive_fd, port, executable, archive = argv
    archive_fd, port = int(archive_fd), int(port)
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(39, 0, 0, 0, 0) != 1:
        return 125
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    limit = min(256, soft) if soft != resource.RLIM_INFINITY else 256
    resource.setrlimit(resource.RLIMIT_NOFILE, (limit, min(limit, hard) if hard != resource.RLIM_INFINITY else limit))
    if mode == 'landlock':
        try:
            restrict(executable, archive_fd, port)
        except OSError:
            return 126
    elif mode != 'trusted-local':
        return 126
    os.execve(executable, [executable, '--address=127.0.0.1', f'--port={port}', archive], os.environ)


def supervise(argv):
    """Parent liveness is an anonymous pipe, not a spawning thread's PID."""
    archive_fd = int(argv[1])
    home = os.getcwd()
    worker = subprocess.Popen([sys.executable, '-I', '-S', __file__, 'child', *argv],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, pass_fds=(archive_fd,), start_new_session=True)
    os.close(archive_fd)
    try:
        print(worker.pid, flush=True)
        while worker.poll() is None:
            if select.select([0], [], [], 0.2)[0] and not os.read(0, 1):
                break
    finally:
        if worker.poll() is None:
            try:
                os.killpg(worker.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                worker.wait(timeout=1)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(worker.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                worker.wait()
        # On owner death no parent remains to remove the isolated temp directory.
        # Remove only our generated private reader directory, never an arbitrary cwd.
        if os.path.basename(home).startswith('openrf-kiwix-') and os.path.dirname(argv[4]) == home:
            # Only remove the known alias from the original working directory.
            try:
                os.unlink(os.path.basename(argv[4]))
                if os.stat(home) == os.stat('.'):
                    os.chdir('/')
                    os.rmdir(home)
            except OSError:
                pass
    return worker.returncode


if __name__ == '__main__':
    try:
        sys.exit(child(sys.argv[2:]) if sys.argv[1] == 'child' else supervise(sys.argv[2:]))
    except (OSError, ValueError, AttributeError):
        sys.exit(125)
