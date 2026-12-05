"""Private API domain routes. Dependencies are imported from their owning modules.
Only the HTTP entrypoints dispatch these handlers after request security gates.
"""
from ..router import Route
from ..response_security import INERT_POLICY, send_security_headers

def audio_devices(self, body):
    from ..surveillance import usb_audio_candidates
    return self._json(200, usb_audio_candidates())


def usb_devices(self, body):
    from ..surveillance import usb_candidates
    return self._json(200, {'devices': usb_candidates(), 'note': 'Local Linux device enumeration only; no camera streams opened.'})


def overview(self, body):
    if self.server.surveillance_live_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_live_motion', 'feature_unavailable')
    if self.server.surveillance_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_motion', 'feature_unavailable')
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    if self.server.surveillance_schedules is None:
        return self._error(503, 'Optional service unavailable: surveillance_schedules', 'feature_unavailable')
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    from ..surveillance import capability_report
    return self._json(200, {'schedules': self.server.surveillance_schedules.status(),
                            'cameras': self.server.surveillance_store.list(),
                            'capabilities': capability_report(),
                            'recordings': self.server.surveillance_recordings.list(),
                            'storage': self.server.surveillance_recordings.storage(),
                            'motion': self.server.surveillance_motion.history(),
                            'live_motion': {'status': self.server.surveillance_live_motion.status(),
                                            'events': self.server.surveillance_live_motion.history()}})


def ptz_read(self, body, route_match):
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    ptz_query = route_match
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    from ..surveillance import usb_ptz_controls
    if urlparse(self.path).query:
        return self._error(400, 'Camera controls do not accept query parameters')
    try:
        source = self.server.surveillance_store.get_source(int(ptz_query.group(1)))
        if source['source'] != 'USB':
            return self._json(200, {'supported': False, 'controls': {}, 'detail': 'ONVIF / network PTZ is not integrated yet.'})
        return self._json(200, usb_ptz_controls(source['location']))
    except SurveillanceError as exc:
        return self._error(404, str(exc))


def thumbnail(self, body, route_match):
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    recording_thumb = route_match
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    if (self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none')
            or urlparse(self.path).query):
        return self._error(403, 'Thumbnail requires same-origin access')
    try:
        thumbnail = self.server.surveillance_recordings.thumbnail(int(recording_thumb.group(1)))
        content = thumbnail.read_bytes()  # bounded by FFmpeg's 192 px image transform
    except (SurveillanceError, OSError):
        return self._error(404, 'Thumbnail unavailable')
    self.send_response(200)
    self.send_header('Content-Type', 'image/jpeg')
    self.send_header('Content-Length', str(len(content)))
    self.send_header('Cache-Control', 'private, max-age=300')
    send_security_headers(self, INERT_POLICY)
    self.end_headers()
    self.wfile.write(content)
    return


def recording_file(self, body, route_match):
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    recording_file = route_match
    from ..surveillance import SurveillanceError
    import re
    from urllib.parse import urlparse
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none') or urlparse(self.path).query not in ('', 'download'):
        return self._error(403, 'Recorded media requires same-origin access')
    try:
        file, mime = self.server.surveillance_recordings.file(int(recording_file.group(1)))
        size = file.stat().st_size
    except (SurveillanceError, OSError):
        return self._error(404, 'Recording unavailable')
    # Support standard browser seeking without ever reading the entire file into RAM.
    byte_range = self.headers.get('Range')
    start, end = 0, size - 1
    if byte_range:
        found = re.fullmatch(r'bytes=([0-9]*)-([0-9]*)', byte_range)
        if not found or not size or (not found.group(1) and not found.group(2)):
            return self._error(416, 'Invalid media byte range')
        if not found.group(1):
            suffix = int(found.group(2))
            if suffix <= 0:
                return self._error(416, 'Invalid media byte range')
            start = max(size - suffix, 0)
        else:
            start = int(found.group(1))
            end = min(int(found.group(2)), size - 1) if found.group(2) else size - 1
        if start >= size or end < start:
            return self._error(416, 'Media byte range is unavailable')
    self.send_response(206 if byte_range else 200)
    self.send_header('Content-Type', mime)
    self.send_header('Content-Length', str(max(end - start + 1, 0)))
    self.send_header('Accept-Ranges', 'bytes')
    if byte_range:
        self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
    self.send_header('Cache-Control', 'no-store')
    send_security_headers(self, INERT_POLICY)
    self.send_header('Content-Disposition', f'attachment; filename="{file.name}"' if urlparse(self.path).query == 'download' else f'inline; filename="{file.name}"')
    self.end_headers()
    try:
        with file.open('rb') as stream:
            stream.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                chunk = stream.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    return


def live(self, body, route_match):
    if self.server.surveillance_previews is None:
        return self._error(503, 'Optional service unavailable: surveillance_previews', 'feature_unavailable')
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    match = route_match
    from ..surveillance import SurveillanceError
    from ..surveillance import capability_report
    from urllib.parse import urlparse
    if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none'):
        return self._error(403, 'Camera streams require same-origin navigation')
    if urlparse(self.path).query:
        return self._error(400, 'Live view does not accept query parameters')
    try:
        camera = self.server.surveillance_store.get_source(int(match.group(1)))
    except SurveillanceError as exc:
        return self._error(404, str(exc))
    if not capability_report()['rtsp_mjpeg_preview']:
        return self._error(503, 'FFmpeg is missing')
    shared_usb = None
    if camera['source'] == 'USB':
        shared_usb = self.server.surveillance_recordings.shared_preview(camera['id'])
        if shared_usb is None:
            with self.server.surveillance_recordings.lock:
                if camera['id'] in self.server.surveillance_recordings.active:
                    return self._error(409, 'USB recording preview is unavailable; recording is still in progress')
    if not self.server.surveillance_previews.semaphore.acquire(blocking=False):
        return self._error(429, 'Maximum two live previews; close another view first')
    delegated = False
    try:
        if not self.server.register_live_stream(self.connection):
            return self._error(503, 'OpenRF is shutting down')
        self.send_response(200)
        self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=openrf')
        self.send_header('Cache-Control', 'no-store')
        send_security_headers(self, INERT_POLICY)
        self.end_headers()
        self.close_connection = True
        if shared_usb is not None:
            shared_usb.stream_to(self.wfile, cancelled=self.server.request_stop.is_set)
        else:
            # run() takes responsibility for the reserved slot, even on error.
            delegated = True
            self.server.surveillance_previews.run(camera['location'], self.wfile, reserved=True, source=camera['source'], camera_id=camera['id'], cancelled=self.server.request_stop.is_set)
    except (SurveillanceError, BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        pass
    finally:
        if not delegated:
            self.server.surveillance_previews.semaphore.release()
    return


def motion_scan(self, body, route_match):
    if self.server.surveillance_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_motion', 'feature_unavailable')
    motion_match = route_match
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Motion scan does not accept query parameters')
    try:
        data = self._decode_body()
        if not isinstance(data, dict) or set(data) != {'sensitivity'}:
            raise SurveillanceError('Motion scan requires a sensitivity setting')
        return self._json(200, self.server.surveillance_motion.scan(int(motion_match.group(1)), data['sensitivity']))
    except (SurveillanceError, ValueError) as exc:
        return self._error(409, str(exc))


def live_motion(self, body, route_match):
    if self.server.surveillance_live_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_live_motion', 'feature_unavailable')
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    live_motion_action = route_match
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Live motion action does not accept query parameters')
    try:
        ident = int(live_motion_action.group(1))
        if live_motion_action.group(2) == 'stop':
            return self._json(200, self.server.surveillance_live_motion.stop(ident))
        body = self._decode_body()
        if not isinstance(body, dict) or set(body) != {'sensitivity'}:
            raise SurveillanceError('Choose a sensitivity before starting live motion')
        source = self.server.surveillance_store.get_source(ident)
        return self._json(200, self.server.surveillance_live_motion.start(source, body['sensitivity']))
    except SurveillanceError as exc:
        return self._error(409, str(exc))


def camera_action(self, body, route_match):
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    if self.server.surveillance_schedules is None:
        return self._error(503, 'Optional service unavailable: surveillance_schedules', 'feature_unavailable')
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    action = route_match
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Camera action does not accept query parameters')
    try:
        camera = self.server.surveillance_store.get_source(int(action.group(1)))
        op = action.group(2)
        if op == 'stop':
            self.server.surveillance_schedules.pause_camera(camera['id'])
            if camera['id'] not in self.server.surveillance_recordings.active:
                return self._json(200, {'state': 'STOPPED', 'note': 'Scheduled recording stopped for the current window.'})
        result = (self.server.surveillance_recordings.start(camera) if op == 'record' else
                  self.server.surveillance_recordings.stop(camera['id']) if op == 'stop' else
                  self.server.surveillance_recordings.snapshot(camera))
        return self._json(200, result)
    except SurveillanceError as exc:
        return self._error(409, str(exc))


def ptz_write(self, body, route_match):
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    ptz_action = route_match
    from ..surveillance import SurveillanceError
    from ..surveillance import set_usb_ptz
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Camera controls do not accept query parameters')
    try:
        source = self.server.surveillance_store.get_source(int(ptz_action.group(1)))
        if source['source'] != 'USB':
            raise SurveillanceError('Network camera PTZ is not supported in this release')
        return self._json(200, set_usb_ptz(source['location'], self._decode_body()))
    except (SurveillanceError, ValueError, TypeError) as exc:
        return self._error(409, str(exc))


def probe(self, body, route_match):
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    probe_match = route_match
    from pathlib import Path
    from ..surveillance import SurveillanceError
    from ..surveillance import probe_camera
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Camera check does not accept query parameters')
    if not self.server.surveillance_probe_lock.acquire(blocking=False):
        return self._error(429, 'Another camera diagnostic is in progress')
    try:
        try:
            source = self.server.surveillance_store.get_source(int(probe_match.group(1)))
        except SurveillanceError as exc:
            status, result = 404, {'error': str(exc)}
        else:
            status = 200
            if source['source'] == 'USB':
                present = Path(source['location']).exists()
                result = {'state': 'DEVICE_PRESENT' if present else 'UNAVAILABLE',
                          'detail': 'Local V4L2 device path exists (not a verified video stream).' if present else 'USB video device is not present.'}
            else:
                result = probe_camera(source['location'])
    finally:
        self.server.surveillance_probe_lock.release()
    # The diagnostic is complete before writing its HTTP response.
    # Sequential clients must not receive a spurious 429 while the
    # preceding request is finishing its socket write.
    return self._json(status, result)


def schedule(self, body):
    if self.server.surveillance_schedules is None:
        return self._error(503, 'Optional service unavailable: surveillance_schedules', 'feature_unavailable')
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    if urlparse(self.path).query:
        return self._error(400, 'Schedule action does not accept query parameters')
    try:
        data = self._decode_body()
        if path.endswith('/arm'):
            if not isinstance(data, dict) or set(data) != {'armed'}:
                raise SurveillanceError('Provide an explicit armed true/false setting')
            return self._json(200, self.server.surveillance_schedules.arm(data['armed']))
        return self._json(200, self.server.surveillance_schedules.add(data))
    except (SurveillanceError, ValueError, TypeError) as exc:
        return self._error(409, str(exc))


def cleanup(self, body):
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    from urllib.parse import urlparse
    from ..surveillance import SurveillanceError
    path = urlparse(self.path).path
    try:
        data = self._decode_body()
        if not isinstance(data, dict) or type(data.get('days')) is not int:
            raise SurveillanceError('A retention age in whole days is required')
        if path.endswith('/preview'):
            if set(data) != {'days'}:
                raise SurveillanceError('Invalid preview fields')
            return self._json(200, self.server.surveillance_recordings.cleanup_preview(data['days']))
        if set(data) != {'days', 'ids'}:
            raise SurveillanceError('Invalid cleanup fields')
        return self._json(200, self.server.surveillance_recordings.cleanup_apply(data['days'], data['ids']))
    except (SurveillanceError, ValueError) as exc:
        return self._error(400, str(exc))


def save_camera(self, body, route_match):
    if self.server.surveillance_live_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_live_motion', 'feature_unavailable')
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    from urllib.parse import urlparse
    from ..surveillance import SurveillanceError
    import re
    path = urlparse(self.path).path
    try:
        body = self._decode_body()
        match = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})', path)
        if match and self.server.surveillance_live_motion.status().get('camera_id') == int(match.group(1)) and self.server.surveillance_live_motion.status().get('state') in ('STARTING', 'MONITORING', 'STOPPING'):
            raise SurveillanceError('Stop the live motion monitor before editing this camera')
        result = self.server.surveillance_store.save(body, int(match.group(1)) if match else None)
        return self._json(200 if match else 201, result)
    except (SurveillanceError, ValueError, TypeError) as exc:
        return self._error(400, str(exc))


def delete_schedule(self, body, route_match):
    if self.server.surveillance_schedules is None:
        return self._error(503, 'Optional service unavailable: surveillance_schedules', 'feature_unavailable')
    scheduled = route_match
    from ..surveillance import SurveillanceError
    try:
        return self._json(200, {'deleted': self.server.surveillance_schedules.remove(int(scheduled.group(1)))})
    except SurveillanceError as exc:
        return self._error(409, str(exc))


def delete_motion(self, body, route_match):
    if self.server.surveillance_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_motion', 'feature_unavailable')
    motion = route_match
    from ..surveillance import SurveillanceError
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Motion deletion does not accept query parameters')
    try:
        return self._json(200, {'deleted': self.server.surveillance_motion.delete_history(int(motion.group(1)))})
    except SurveillanceError as exc:
        return self._error(400, str(exc))


def delete_recording(self, body, route_match):
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    recorded = route_match
    from ..surveillance import SurveillanceError
    try:
        return self._json(200, {'deleted': self.server.surveillance_recordings.delete(int(recorded.group(1)))})
    except SurveillanceError as exc:
        return self._error(409, str(exc))


def delete_camera(self, body, route_match):
    if self.server.surveillance_live_motion is None:
        return self._error(503, 'Optional service unavailable: surveillance_live_motion', 'feature_unavailable')
    if self.server.surveillance_recordings is None:
        return self._error(503, 'Optional service unavailable: surveillance_recordings', 'feature_unavailable')
    if self.server.surveillance_schedules is None:
        return self._error(503, 'Optional service unavailable: surveillance_schedules', 'feature_unavailable')
    if self.server.surveillance_store is None:
        return self._error(503, 'Optional service unavailable: surveillance_store', 'feature_unavailable')
    match = route_match
    camera_id = int(match.group(1))
    live = self.server.surveillance_live_motion.status()
    if live.get('camera_id') == camera_id and live.get('state') in ('STARTING', 'MONITORING', 'STOPPING'):
        return self._error(409, 'Stop live motion monitoring before removing this camera')
    if camera_id in self.server.surveillance_recordings.active:
        return self._error(409, 'Stop the camera recording before deleting its configuration')
    from ..surveillance import SurveillanceError
    try:
        self.server.surveillance_schedules.remove_camera(camera_id)
        return self._json(200, {'deleted': self.server.surveillance_store.delete(camera_id)})
    except SurveillanceError as exc:
        return self._error(409, str(exc))


ROUTES = (
    Route('GET', '/api/surveillance/audio-devices', audio_devices),
    Route('GET', '/api/surveillance/usb-devices', usb_devices),
    Route('GET', '/api/surveillance', overview),
    Route('GET', '/api/surveillance/cameras/([1-9][0-9]{0,9})/ptz', ptz_read, pattern=True),
    Route('GET', '/api/surveillance/recordings/([1-9][0-9]{0,9})/thumbnail', thumbnail, pattern=True),
    Route('GET', '/api/surveillance/recordings/([1-9][0-9]{0,9})/file', recording_file, pattern=True),
    Route('GET', '/api/surveillance/cameras/([1-9][0-9]{0,9})/live', live, pattern=True),
    Route('POST', '/api/surveillance/recordings/([1-9][0-9]{0,9})/motion-scan', motion_scan, pattern=True, stage="early"),
    Route('POST', '/api/surveillance/cameras/([1-9][0-9]{0,9})/motion/(start|stop)', live_motion, pattern=True, stage="early"),
    Route('POST', '/api/surveillance/cameras/([1-9][0-9]{0,9})/(record|stop|snapshot)', camera_action, pattern=True, stage="early"),
    Route('POST', '/api/surveillance/cameras/([1-9][0-9]{0,9})/ptz', ptz_write, pattern=True, stage="early"),
    Route('POST', '/api/surveillance/cameras/([1-9][0-9]{0,9})/probe', probe, pattern=True, stage="early"),
    Route('POST', '/api/surveillance/schedules', schedule, stage="early"),
    Route('POST', '/api/surveillance/schedules/arm', schedule, stage="early"),
    Route('POST', '/api/surveillance/cleanup/preview', cleanup, stage="early"),
    Route('POST', '/api/surveillance/cleanup/apply', cleanup, stage="early"),
    Route('POST', '/api/surveillance/cameras(?:/[1-9][0-9]{0,9})?', save_camera, pattern=True, stage="early"),
    Route('DELETE', '/api/surveillance/schedules/([1-9][0-9]{0,9})', delete_schedule, pattern=True),
    Route('DELETE', '/api/surveillance/motion-scans/([1-9][0-9]{0,9})', delete_motion, pattern=True),
    Route('DELETE', '/api/surveillance/recordings/([1-9][0-9]{0,9})', delete_recording, pattern=True),
    Route('DELETE', '/api/surveillance/cameras/([1-9][0-9]{0,9})', delete_camera, pattern=True),
)
