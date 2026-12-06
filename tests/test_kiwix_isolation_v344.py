"""Policy, parent-death and (when supported) actual kernel enforcement tests."""
import errno
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from openrf import kiwix_isolation as isolation
from openrf import survival_kiwix as reader
from openrf.survival_library import Library


class IsolationTests(unittest.TestCase):
    def test_policy_defaults_and_no_guest_fallback(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(isolation, 'landlock_abi', return_value=0):
            self.assertIsNone(reader.isolation_mode())
            self.assertFalse(reader.guest_kiwix_enabled())
            with patch.dict(os.environ, {'OPENRF_ALLOW_UNISOLATED_KIWIX':'1', 'OPENRF_ENABLE_GUEST_KIWIX':'1'}):
                self.assertEqual(reader.isolation_mode(), 'trusted-local')
                self.assertFalse(reader.guest_kiwix_enabled())
        with patch.dict(os.environ, {}, clear=True), patch.object(isolation, 'landlock_abi', return_value=4):
            self.assertEqual(reader.isolation_mode(), 'landlock')
            self.assertFalse(reader.guest_kiwix_enabled())
            with patch.dict(os.environ, {'OPENRF_ENABLE_GUEST_KIWIX':'1'}):
                self.assertTrue(reader.guest_kiwix_enabled())
                with patch.dict(os.environ, {'OPENRF_DISABLE_NATIVE_KIWIX':'1'}):
                    self.assertFalse(reader.guest_kiwix_enabled())

    def test_unsupported_launch_fails_before_spawning(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True), \
             patch.object(isolation, 'landlock_abi', return_value=0), patch.object(reader.subprocess, 'Popen') as launch:
            r = reader.KiwixReader(Library(Path(tmp)/'library.db'))
            try:
                with self.assertRaisesRegex(ValueError, 'isolation unavailable'):
                    r.start('archive.zim')
                launch.assert_not_called()
                self.assertFalse(r.status()['enabled'])
                self.assertIsNone(r.status()['url'])
            finally:
                r.close()

    def test_ipv6_evidence_is_fail_closed(self):
        for code, expected in ((errno.EAFNOSUPPORT, False), (errno.EPROTONOSUPPORT, False),
                               (errno.EACCES, True), (errno.EMFILE, True)):
            with self.subTest(code=code), patch.object(reader.socket, 'socket', side_effect=OSError(code, 'fixture')):
                self.assertEqual(reader.ipv6_available(), expected)

    def test_missing_tcp6_requires_disabled_ipv6_evidence(self):
        from types import SimpleNamespace
        original = Path.open
        def missing(path, *args, **kwargs):
            if path.name == 'tcp6':
                raise FileNotFoundError('fixture: tcp6 absent')
            return original(path, *args, **kwargs)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); sock.listen()
            proc = SimpleNamespace(pid=os.getpid(), poll=lambda: None)
            with patch.object(Path, 'open', missing):
                with patch.object(reader, 'ipv6_available', return_value=False):
                    self.assertTrue(reader.owns_loopback_listener(proc, sock.getsockname()[1]))
                with patch.object(reader, 'ipv6_available', return_value=True):
                    self.assertFalse(reader.owns_loopback_listener(proc, sock.getsockname()[1]))

    def test_archive_ctime_detects_same_size_restored_mtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); media = base/'media'; media.mkdir()
            archive = media/'sample.zim'; archive.write_bytes(b'ZIM\x04alpha')
            lib = Library(base/'library.db'); lib.set_root(media); lib.scan()
            r = reader.KiwixReader(lib)
            before = r.fingerprint(archive.name)
            st = archive.stat()
            archive.write_bytes(b'ZIM\x04bravo')
            os.utime(archive, ns=(st.st_atime_ns, st.st_mtime_ns))
            self.assertNotEqual(before, r.fingerprint(archive.name))
            r.close()

    def test_guardian_closes_reader_after_parent_sigkill(self):
        # Separate operator process so SIGKILL does not terminate the test runner.
        code = '''import os, sys, time, socket
from pathlib import Path
from openrf.survival_kiwix import SupervisedReader
base=Path(sys.argv[1]); archive=base/'sample.zim'; archive.write_bytes(b'ZIM\\x04fixture')
with archive.open('rb') as f:
    alias=base/'alias.zim';alias.symlink_to(f'/proc/self/fd/{f.fileno()}')
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    r=SupervisedReader(str(base/'fake'),str(alias),f.fileno(),port,'trusted-local',str(base))
print(r.pid,port,flush=True)
while True: time.sleep(1)
'''
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp)/'fake'
            fake.write_text('#!/usr/bin/env python3\nimport sys\nfrom http.server import HTTPServer, BaseHTTPRequestHandler\nHTTPServer(("127.0.0.1",int(sys.argv[2].split("=")[1])),BaseHTTPRequestHandler).serve_forever()\n')
            fake.chmod(0o700)
            with subprocess.Popen([sys.executable,'-c',code,tmp], stdout=subprocess.PIPE, text=True) as parent:
                try:
                    self.assertTrue(select.select([parent.stdout],[],[],5)[0])
                    pid, port = map(int,parent.stdout.readline().split())
                    deadline = time.monotonic()+5
                    while True:
                        try:
                            with socket.create_connection(('127.0.0.1',port),timeout=.2): break
                        except OSError:
                            self.assertLess(time.monotonic(),deadline); time.sleep(.05)
                    os.kill(parent.pid, signal.SIGKILL); parent.wait(timeout=3)
                    deadline = time.monotonic()+5
                    while Path(f'/proc/{pid}').exists() and time.monotonic()<deadline: time.sleep(.05)
                    self.assertFalse(Path(f'/proc/{pid}').exists())
                    with self.assertRaises(OSError): socket.create_connection(('127.0.0.1',port),timeout=.2)
                finally:
                    if parent.poll() is None: parent.kill()

    @unittest.skipUnless(isolation.landlock_abi() >= 4, 'kernel Landlock ABI 4 unavailable')
    def test_real_kernel_denies_private_file_and_outbound_tcp(self):
        # Do not change the test runner's security domain. Probe in a fresh child.
        code = '''import ctypes,sys,socket,os
from openrf.kiwix_isolation import restrict
archive,secret,port=sys.argv[1:];port=int(port)
with open(archive,'rb') as f:
    assert ctypes.CDLL(None).prctl(38,1,0,0,0)==0
    restrict(sys.executable,f.fileno(),port)
    assert f.read()==b'archive'
    assert open(archive,'rb').read()==b'archive'
    try: open(secret,'rb')
    except PermissionError: pass
    else: raise AssertionError('private file readable')
    with socket.socket() as s:
        try:s.connect(('127.0.0.1',port))
        except PermissionError:pass
        else:raise AssertionError('TCP connect not denied')
    with socket.socket() as s:s.bind(('127.0.0.1',port))
'''
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp)/'archive'; archive.write_bytes(b'archive')
            secret = Path(tmp)/'admin.token'; secret.write_bytes(b'fixture secret')
            with socket.socket() as s:
                s.bind(('127.0.0.1',0)); port = s.getsockname()[1]
            subprocess.run([sys.executable,'-c',code,str(archive),str(secret),str(port)],check=True,timeout=10)
