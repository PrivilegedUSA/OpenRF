"""One bounded regional camera job per server; independent of HTTP clients."""
import threading
from copy import deepcopy
from . import camera_catalog

class CameraJobError(RuntimeError):
    """Expected camera job conflict or startup rejection."""


class ImportManager:
    def __init__(self, repo):
        self.repo = repo
        self.lock = threading.Lock()
        self.state = dict(phase='idle', running=False)
        self.thread = None
        self.closed = False
        self.cancel = threading.Event()

    def status(self):
        with self.lock:
            return deepcopy(self.state)

    def update(self, **values):
        with self.lock:
            self.state.update(values)

    def start(self, bounds, types=None):
        camera_catalog.bbox_value(bounds, narrow=True)
        types = camera_catalog.import_types(types)
        with self.lock:
            if self.closed:
                raise CameraJobError('Camera import manager is shutting down.')
            if self.state['running'] or (self.thread is not None and self.thread.is_alive()):
                raise CameraJobError('Camera area import is already running.')
            self.state = dict(phase='connecting', running=True, bounds=list(bounds), types=types, errors=[], received_bytes=0, total_bytes=None)
            try:
                self.thread = threading.Thread(target=self.run, args=(list(bounds), types), daemon=True, name='OpenRF-regional-cameras')
                self.thread.start()
            except Exception as exc:
                self.thread = None
                self.state.update(phase='failed', running=False, error=f'Unable to start camera import worker: {type(exc).__name__}')
                raise CameraJobError('Unable to start camera import worker.') from exc
        return self.status()

    def close(self, timeout=1.0):
        with self.lock:
            self.closed = True
            self.cancel.set()
            thread = self.thread
        if thread is not None:
            thread.join(timeout=timeout)
            return not thread.is_alive()
        return True

    def progress(self, **values):
        if self.cancel.is_set():
            raise camera_catalog.ImportCancelled("Regional camera import cancelled during shutdown.")
        self.update(**values)

    def run(self, bounds, types):
        try:
            result = camera_catalog.import_feed(self.repo, bounds,
                fetch=lambda: camera_catalog._read_osm_area(bounds, self.progress, types),
                progress=self.progress, types=types, cancelled=self.cancel.is_set)
            result['source'] = self.status().get('provider') or result['source']
            self.update(phase='complete', running=False, result=result)
        except camera_catalog.ImportCancelled:
            self.update(phase='cancelled', running=False, error='Regional camera import cancelled during shutdown.')
        except camera_catalog.AreaDataError as exc:
            self.update(phase='failed', running=False, error=str(exc))
        except Exception as exc:
            self.update(phase='failed', running=False, error=f'Camera import failed ({type(exc).__name__}). Saved cameras remain available.')
