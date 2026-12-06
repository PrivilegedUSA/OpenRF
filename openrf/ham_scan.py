"""Bounded RTL-SDR memory scan. Audio activity is not RF power or carrier detection."""
from __future__ import annotations
from .request_errors import RequestValidationError
import array
import copy
import io
import math
import sys
import threading
import time
import wave
from . import ham_operating
from .radio import RadioError

MAX_CHANNELS = 20


def plan(repo, body):
    if not isinstance(body, dict) or set(body) != {'source','dwell_seconds','activity_threshold','priority_id'}:
        raise RequestValidationError('Provide source, dwell_seconds, activity_threshold and priority_id only')
    source, dwell, threshold, priority = (body[k] for k in ('source','dwell_seconds','activity_threshold','priority_id'))
    if source not in ('vfo','memories') or type(dwell) is not int or not 5 <= dwell <= 15:
        raise RequestValidationError('Choose saved VFO or included memories and 5–15 seconds dwell')
    if threshold is not None and (type(threshold) is not int or not 1 <= threshold <= 100):
        raise RequestValidationError('Audio activity threshold must be null or 1–100 percent')
    if priority is not None and (type(priority) is not int or priority <= 0 or source != 'memories'):
        raise RequestValidationError('Choose an included memory for priority')
    data = ham_operating.status(repo)
    channels = [dict(id=None,name='Saved VFO',**data['vfo'])] if source == 'vfo' else [m for m in data['memories'] if m['scan']]
    if not 1 <= len(channels) <= MAX_CHANNELS:
        raise RequestValidationError('Include 1–20 memories per bounded scan; exclude others in the console')
    if priority is not None:
        if not any(m['id']==priority for m in channels): raise RequestValidationError('Priority memory is not included')
        channels.sort(key=lambda m:m['id'] != priority)
    return [{'id':m['id'],'name':m['name'],'frequency_hz':m['config']['frequency_hz']} for m in channels],dwell,threshold


def audio_activity(wav):
    with wave.open(io.BytesIO(wav),'rb') as reader:
        if reader.getsampwidth()!=2 or reader.getnchannels()!=1: raise RequestValidationError('Unexpected PCM format')
        pcm = array.array('h',reader.readframes(reader.getnframes()))
    if sys.byteorder != 'little': pcm.byteswap()
    # Relative demodulated audio RMS; not RSSI, SNR, carrier or speech detection.
    if not pcm: raise RequestValidationError('No audio frames')
    return round(100 * math.sqrt(sum(x*x for x in pcm)/len(pcm))/32768, 2)


class HamScan:
    def __init__(self, receiver):
        self.receiver=receiver
        self.lock=threading.RLock()
        self.cancel=threading.Event()
        self.worker=None
        self.closed=False
        self.record={'state':'IDLE','results':[],'current':None,'transmit_enabled':False}

    def status(self):
        with self.lock:
            current=self.receiver.status()
            sample=current.get('current') or {}
            return {**copy.deepcopy(self.record),'running':self.worker is not None,
                    'available_sample_id':sample.get('id') if not current['running'] and sample.get('state')=='READY' else None}

    def start(self, repo, body):
        channels,dwell,threshold=plan(repo,body)
        with self.lock:
            if self.closed or self.worker is not None or self.receiver.status()['running']:
                raise RadioError('Receiver is busy or shutting down','receiver_busy')
            if not self.receiver.status()['rtl_fm_available']:
                raise RadioError('Install rtl-sdr and connect a compatible receiver','rtl_fm_missing',503)
            self.cancel.clear()
            self.record={'state':'RUNNING','results':[],'current':None,'total':len(channels),
                         'dwell_seconds':dwell,'activity_threshold':threshold,'transmit_enabled':False}
            try:
                self.worker=threading.Thread(target=self._run,args=(channels,dwell,threshold),daemon=True)
                self.worker.start()
            except Exception as exc:
                self.worker=None
                self.record.update(state='FAILED',error='Scan worker could not start.')
                raise RadioError('Scan worker could not start.', 'radio_start_failed', 503) from exc
            return self.status()

    def _run(self, channels, dwell, threshold):
        state='COMPLETE'; error=None; ident=None
        try:
            for channel in channels:
                if self.cancel.is_set(): break
                with self.lock: self.record['current']=dict(channel)
                sample=self.receiver.start({'frequency_mhz':channel['frequency_hz']/1e6,'mode':'nfm','duration_seconds':dwell})
                ident=sample['id']
                deadline=time.monotonic()+dwell+8
                while self.receiver.status()['running']:
                    if self.cancel.wait(.15):
                        try: self.receiver.stop()
                        except RadioError: pass
                        # Wait for the bounded receiver cleanup before releasing reservation.
                        break
                    if time.monotonic()>deadline: raise RadioError('Receiver capture timed out')
                if self.cancel.is_set(): break
                current=self.receiver.status()['current'] or {}
                if current.get('id')!=ident or current.get('state')!='READY':
                    raise RadioError(current.get('error') or 'No completed receive sample')
                rms=audio_activity(self.receiver.audio(ident))
                hit=threshold is not None and rms>=threshold
                with self.lock:
                    self.record['results'].append({**channel,'audio_rms_percent':rms,'activity_candidate':hit,'sample_id':ident,
                        'capture_state':'READY','receiver_verified':False})
                    self.record['state']='HOLD' if hit else 'RUNNING'
                if hit and self.cancel.wait(10): break
            if self.cancel.is_set(): state='STOPPED'
        except Exception as exc:
            state='FAILED'; error=str(exc)
        finally:
            if ident is not None:
                current=self.receiver.status()
                if current['running'] and (current['current'] or {}).get('id')==ident:
                    try: self.receiver.stop()
                    except RadioError: pass
                    # Existing receiver retains its own busy flag until child cleanup.
            with self.lock:
                self.record.update(state=state,error=error,current=None)
                self.worker=None

    def stop(self):
        with self.lock:
            self.cancel.set()
            return self.status()

    def close(self):
        with self.lock:
            self.closed=True; self.cancel.set(); worker=self.worker
        if worker: worker.join(timeout=3)
        return worker is None or not worker.is_alive()
