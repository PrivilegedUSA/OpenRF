"""Optional Kolibri CLI bridge. No automatic installation or network imports."""
from __future__ import annotations
from .request_errors import RequestValidationError
import itertools
import os
from pathlib import Path
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import threading

CHANNEL = re.compile(r'[0-9a-f]{32}\Z')
ROW = re.compile(r'^\s*(\d+)\s+([0-9a-f]{32})\s+(.+?)\s*$')
MAX_CHANNELS = 1000


def service_port():
    """Use the same explicit port override as Kolibri; never probe arbitrary hosts."""
    raw = os.environ.get("KOLIBRI_HTTP_PORT", "8080")
    if not re.fullmatch(r"[0-9]{1,5}", raw) or not 1 <= int(raw) <= 65535:
        return None
    return int(raw)


def configuration():
    home = Path(os.environ.get('KOLIBRI_HOME') or Path.home()/'.kolibri').expanduser().resolve()
    executable = shutil.which('kolibri')
    # Never implicitly create a new installation or choose a different account.
    return executable, home, home.joinpath('db.sqlite3').is_file()


def identity(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def media(path):
    if not isinstance(path,str) or not path or len(path)>4096 or '\x00' in path:
        raise RequestValidationError('Enter an absolute Linux path to a trusted KOLIBRI_DATA folder')
    root = Path(path).expanduser()
    if not root.is_absolute(): raise RequestValidationError('An absolute Linux path is required')
    root = root.resolve(strict=True)
    if root.name != 'KOLIBRI_DATA' or not root.is_dir():
        raise RequestValidationError('Select the KOLIBRI_DATA folder, not the entire drive')
    db = root/'content'/'databases'
    if db.resolve() != db or not db.is_dir(): raise RequestValidationError('Kolibri channel database folder not found or is a symlink')
    return root, db


def scan(path):
    root, db = media(path)
    channels = []
    for index,file in enumerate(itertools.islice(db.iterdir(), MAX_CHANNELS+1)):
        if index>=MAX_CHANNELS: raise RequestValidationError('Too many channel databases; use native Kolibri import')
        if file.suffix=='.sqlite3' and CHANNEL.fullmatch(file.stem) and not file.is_symlink() and file.is_file():
            channels.append({'id':file.stem,'database_bytes':file.stat().st_size})
    return {'path':str(root),'channels':sorted(channels,key=lambda c:c['id']), 'note':'Database sizes only; resource sizes and completeness are not verified. Use trusted exports.'}


def parse_inventory(raw):
    if len(raw)>1024*1024: raise OSError('Kolibri channel inventory exceeded limit')
    text=raw.decode('utf-8','replace'); rows=[]; seen=set()
    for line in text.splitlines():
        match=ROW.fullmatch(line)
        if match:
            pos, cid, name=match.groups()
            if cid in seen or len(rows)>=MAX_CHANNELS: raise OSError('Unexpected Kolibri inventory')
            seen.add(cid);rows.append({'position':int(pos),'id':cid,'name':name[:500]})
    # A successful exit alone is not proof of a recognized inventory.
    if not re.search(r'^\s*Pos\s+ID\s+Name\s*$',text,re.M|re.I):
        raise OSError('Unrecognized Kolibri channel list; use native interface')
    return rows


class Education:
    def __init__(self):
        self.guard=threading.RLock(); self.operation=threading.Lock()
        self.process=None; self.closed=False; self.worker=None
        self.job={'state':'idle'}

    def status(self):
        executable,home,existing=configuration()
        port=service_port()
        responding=False
        if port is not None:
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=.3): responding=True
            except OSError: pass
        try: free=shutil.disk_usage(home).free if existing else None
        except OSError: free=None
        with self.guard: job=dict(self.job)
        return {'cli_available':bool(executable),'home_initialized':existing,'home':str(home),
                'home_free_bytes':free,'port':port,'url':f'http://127.0.0.1:{port}/' if port else None,'service':'port_responding_unverified' if responding else 'port_unavailable',
                'busy':self.operation.locked(),'job':job}

    def _config(self):
        executable, home, existing=configuration()
        if not executable or not existing: raise RequestValidationError('Install and initialize Kolibri under the same OS account first')
        return str(Path(executable).resolve()), home

    def _run(self, executable, home, args, timeout, capture=False):
        env={**os.environ,'KOLIBRI_HOME':str(home)}
        # Fixed executable/arguments; no shell, privilege escalation or user-supplied flags.
        with tempfile.TemporaryFile() as output:
            with self.guard:
                if self.closed: raise OSError('OpenRF is shutting down')
                if self.process is not None and self.process.poll() is None:
                    raise OSError('Previous Kolibri command is still stopping')
                proc=subprocess.Popen([executable,'manage',*args],env=env,stdin=subprocess.DEVNULL,
                    stdout=output if capture else subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                self.process=proc
            try:
                if proc.wait(timeout=timeout)!=0: raise OSError('Kolibri command failed; inspect Kolibri logs')
                if capture:
                    output.seek(0);return output.read(1024*1024+1)
            except subprocess.TimeoutExpired as exc:
                self._terminate(proc);raise OSError('Kolibri command timed out; inspect native inventory') from exc
            finally:
                with self.guard:
                    if self.process is proc and proc.poll() is not None:self.process=None

    @staticmethod
    def _terminate(proc):
        if proc.poll() is not None:return
        try: os.killpg(proc.pid,signal.SIGTERM)
        except ProcessLookupError:return
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            try: os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait(timeout=3)

    def inventory(self):
        if not self.operation.acquire(False):raise RequestValidationError('Kolibri operation already in progress')
        try:
            exe,home=self._config()
            return {'channels':parse_inventory(self._run(exe,home,['listchannels'],30,True)),
                    'note':'CLI channel list; not proof that every resource is available offline.'}
        finally:self.operation.release()

    def start(self, body):
        if (not isinstance(body,dict) or set(body)!={'confirm','path','channel'} or body['confirm'] is not True
                or not isinstance(body['channel'],str) or not CHANNEL.fullmatch(body['channel'])):
            raise RequestValidationError('Confirm a valid 32-character channel ID and trusted local export')
        if not self.operation.acquire(False):raise RequestValidationError('Kolibri operation already in progress')
        try:
            exe,home=self._config();root,db=media(body['path']);cid=body['channel']; source=db/(cid+'.sqlite3')
            if source.is_symlink() or not source.is_file():raise RequestValidationError('Selected channel database not found')
            if root==home or home in root.parents or root in home.parents:raise RequestValidationError('Use a separate exported KOLIBRI_DATA directory')
            root_stat=identity(root)[:2]; source_stat=identity(source)
            with self.guard:
                if self.closed:raise OSError('OpenRF is shutting down')
                self.job={'state':'running','phase':'channel database','channel':cid}
                self.worker=threading.Thread(target=self._import,args=(exe,home,root,source,root_stat,source_stat,cid),daemon=True)
                try:self.worker.start()
                except RuntimeError:
                    self.worker=None;self.job.update(state='failed',phase='Could not start import worker; retry explicitly')
                    raise RequestValidationError('Could not start import worker') from None
                return dict(self.job)
        except BaseException:
            self.operation.release();raise

    def _import(self,exe,home,root,source,root_stat,source_stat,cid):
        try:
            for action,phase in [('importchannel','channel database'),('importcontent','channel resources')]:
                with self.guard:
                    if self.closed:raise OSError('OpenRF is shutting down')
                    self.job['phase']=phase
                if identity(root)[:2]!=root_stat or source.is_symlink() or identity(source)!=source_stat:
                    raise OSError('Export media changed; inspect native inventory before retrying')
                self._run(exe,home,[action,'disk',cid,str(root)],6*3600)
            with self.guard:self.job.update(state='complete',phase='commands completed; verify in Kolibri')
        except (OSError,ValueError,subprocess.SubprocessError):
            with self.guard:self.job.update(state='failed',phase='Import not confirmed; inspect Kolibri and retry explicitly')
        finally:self.operation.release()

    def close(self):
        with self.guard:
            self.closed=True; proc=self.process; worker=self.worker
        if proc is not None:
            try:self._terminate(proc)
            except (OSError,subprocess.SubprocessError):pass
        if worker is not None and worker is not threading.current_thread():worker.join(timeout=4)
        with self.guard:
            if self.process is not None and self.process.poll() is not None:self.process=None
            return self.process is None and (worker is None or not worker.is_alive()) and not self.operation.locked()
