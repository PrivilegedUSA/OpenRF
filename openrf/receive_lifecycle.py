"""Bounded shutdown of an owned receive-only subprocess and its worker."""
import subprocess
import threading


def exited(process):
    if process is None:
        return True
    try:
        poll = getattr(process, 'poll', None)
        return (poll() if poll else process.returncode) is not None
    except OSError:
        return False


def close_exited_pipes(process):
    """Close pipes only when the child has exited and its reader is done."""
    if not exited(process):
        return False
    if process is not None:
        for name in ('stdin', 'stdout', 'stderr'):
            stream = getattr(process, name, None)
            if stream is not None and not stream.closed:
                try:
                    stream.close()
                except OSError:
                    return False
    return True


def stop_receiver(process, worker, timeout=2):
    """Never compete with a live worker for its subprocess pipes.

    Return False when a worker or child still needs cleanup. Call outside
    manager locks; a caller must retain ownership until a later retry.
    """
    if not exited(process):
        try:
            process.terminate()
        except OSError:
            pass
    if worker is threading.current_thread():
        return False
    if worker is not None and worker.ident is not None:
        worker.join(timeout)
        if worker.is_alive():
            if not exited(process):
                try:
                    process.kill()
                except OSError:
                    pass
            worker.join(timeout)
            if worker.is_alive():
                return False
    if not exited(process):
        try:
            process.kill()
            wait = getattr(process, "wait", None)
            if wait is not None:
                wait(timeout=timeout)
            else:
                process.communicate(timeout=timeout)
        except (OSError, ValueError, subprocess.SubprocessError):
            return False
    return close_exited_pipes(process)
