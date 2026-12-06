"""Receive-only APRS subset. No KISS writes, radio commands, uploads or disk log."""
from __future__ import annotations
from .request_errors import RequestValidationError
import collections
import re
import socket
import threading
import time
from datetime import datetime, timezone

MAX_PACKETS = 200
MAX_FRAME = 512
SESSION_SECONDS = 300
CALL = re.compile(r'[A-Z0-9]{1,6}(?:-(?:[0-9]|1[0-5]))?\Z')
POS = re.compile(r'(\d{2})(\d{2}\.\d{2})([NS])([/\\A-Z0-9])(\d{3})(\d{2}\.\d{2})([EW])([!-~])', re.ASCII)


def parse_tnc2(line):
    if not isinstance(line, str) or not 1 <= len(line) <= MAX_FRAME or any(not 32 <= ord(c) <= 126 for c in line):
        raise RequestValidationError('Expected a printable ASCII TNC2 packet (maximum 512 characters)')
    head, sep, payload = line.partition(':')
    source, arrow, routing = head.partition('>')
    route = routing.split(',')
    if not sep or not arrow or not CALL.fullmatch(source) or not CALL.fullmatch(route[0]) or len(route) > 9 or not payload:
        raise RequestValidationError('Invalid TNC2 source, destination or payload')
    if any(not CALL.fullmatch(p.removesuffix('*')) for p in route[1:]):
        raise RequestValidationError('Unsupported TNC2 path (RF addresses only)')
    result = dict(source=source, destination=route[0], kind='unsupported', text='Unsupported APRS packet type', position=None, addressee=None, message_id=None)
    if payload[0] == ':' and len(payload) >= 11 and payload[10] == ':':
        recipient = payload[1:10].strip()
        if recipient and re.fullmatch(r'[A-Z0-9-]{1,9}', recipient):
            msg = payload[11:]
            result.update(kind='message', addressee=recipient, text=msg)
            receipt = re.fullmatch(r'(ack|rej)([A-Za-z0-9]{1,5})', msg)
            if receipt:
                result.update(kind='acknowledgement' if receipt[1]=='ack' else 'rejection', message_id=receipt[2])
            else:
                ident = re.search(r'\{([A-Za-z0-9]{1,5})$', msg)
                if ident: result.update(message_id=ident[1], text=msg[:ident.start()])
    elif payload[0] in '!=':
        m = POS.match(payload[1:])
        if m:
            ld,lm,ns,table,od,om,ew,symbol = m.groups()
            lat, lon = int(ld)+float(lm)/60, int(od)+float(om)/60
            if float(lm)<60 and float(om)<60 and lat<=90 and lon<=180:
                result.update(kind='position', text='Station-reported position (unverified)', position={'lat':round(lat*(-1 if ns=='S' else 1),6),'lon':round(lon*(-1 if ew=='W' else 1),6)})
    elif payload[0] == '>':
        result.update(kind='status', text=payload[1:])
    return result


def ax25_tnc2(frame):
    """KISS payload without FCS; accept only AX.25 UI / no layer 3 PID."""
    if not 16 <= len(frame) <= MAX_FRAME: raise RequestValidationError('Invalid AX.25 length')
    addresses=[]; pos=0
    while True:
        if len(addresses)>=10 or pos+7>len(frame): raise RequestValidationError('Invalid AX.25 address chain')
        raw=frame[pos:pos+7]; pos+=7
        if any(b&1 for b in raw[:6]): raise RequestValidationError('Invalid AX.25 address')
        name=''.join(chr(b>>1) for b in raw[:6]).rstrip(' ')
        ssid=(raw[6]>>1)&15
        call=name+(f'-{ssid}' if ssid else '')
        if not CALL.fullmatch(call): raise RequestValidationError('Invalid AX.25 callsign')
        addresses.append(call+('*' if len(addresses)>=2 and raw[6]&128 else ''))
        if raw[6]&1: break
    if len(addresses)<2 or frame[pos:pos+2] not in (b'\x03\xf0',b'\x13\xf0'): raise RequestValidationError('Not an AX.25 UI text frame')
    return addresses[1]+'>'+','.join([addresses[0],*addresses[2:]])+':'+frame[pos+2:].decode('ascii')


class KissDecoder:
    def __init__(self): self.buf=bytearray(); self.started=False; self.bad=False; self.escaped=False
    def feed(self, chunk):
        for b in chunk:
            if b==0xc0:
                if self.started and not self.bad and not self.escaped and self.buf and self.buf[0]&15==0:
                    yield bytes(self.buf[1:])
                self.buf.clear(); self.started=True; self.bad=False; self.escaped=False
            elif self.started and not self.bad:
                if self.escaped:
                    if b not in (0xdc,0xdd): self.bad=True; continue
                    self.buf.append(0xc0 if b==0xdc else 0xdb); self.escaped=False
                elif b==0xdb: self.escaped=True
                else: self.buf.append(b)
                if len(self.buf)>MAX_FRAME+1: self.bad=True; self.buf.clear()


class AprsReceiver:
    def __init__(self, connect=socket.create_connection):
        self.connect=connect; self.lock=threading.RLock(); self.packets=collections.deque(maxlen=MAX_PACKETS)
        self.state='IDLE'; self.error=''; self.rejected=0; self.thread=None; self.stop_event=threading.Event(); self.closed=False
    def status(self):
        with self.lock:
            return dict(state=self.state, running=self.thread is not None and self.thread.is_alive(), error=self.error, rejected=self.rejected,
                        packets=list(reversed(self.packets)), transmit_enabled=False, storage='MEMORY_ONLY', endpoint='127.0.0.1:8001')
    def _append(self, packet, origin):
        with self.lock:
            # Keep one position per reporting station, never build movement tracks.
            if packet['kind']=='position':
                kept=[p for p in self.packets if not (p['kind']=='position' and p['source']==packet['source'] and p['origin']==origin)]
                self.packets.clear(); self.packets.extend(kept)
            self.packets.append(dict(packet, origin=origin, observed_utc=datetime.now(timezone.utc).isoformat(), rf_verified=False))
    def import_text(self, body):
        if set(body)!={'text'} or not isinstance(body['text'],str) or len(body['text'])>32768: raise RequestValidationError('Supply up to 32 KiB of TNC2 text')
        lines=[x for x in body['text'].splitlines() if x.strip()]
        if not 1<=len(lines)<=100: raise RequestValidationError('Supply 1–100 TNC2 lines')
        valid=[]; errors=[]
        for i,line in enumerate(lines,1):
            try: valid.append(parse_tnc2(line))
            except ValueError as exc: errors.append({'line':i,'error':str(exc)})
        for p in valid: self._append(p,'HISTORICAL_IMPORT')
        return {'accepted':len(valid),'errors':errors,**self.status()}
    def start(self, body):
        if body!={'confirm_receive_only':True} or body.get('confirm_receive_only') is not True: raise RequestValidationError('Confirm receive-only hardware and local TNC')
        with self.lock:
            if self.closed or (self.thread and self.thread.is_alive()): raise RequestValidationError('Receiver unavailable or already running')
            self.stop_event.clear(); self.state='CONNECTING'; self.error=''; self.rejected=0
            try:
                self.thread=threading.Thread(target=self._run,daemon=True)
                self.thread.start()
            except Exception as exc:
                self.thread=None; self.state='ERROR'; self.error='APRS worker could not start.'
                raise RequestValidationError('Unable to start APRS receiver; check local hardware') from exc
            return self.status()
    def _run(self):
        deadline=time.monotonic()+SESSION_SECONDS; decoder=KissDecoder(); state='STOPPED'; error=''
        try:
            with self.connect(('127.0.0.1',8001),timeout=2) as sock:
                sock.settimeout(.5)
                with self.lock: self.state='LISTENING'
                while not self.stop_event.is_set() and time.monotonic()<deadline:
                    try: chunk=sock.recv(4096)
                    except socket.timeout: continue
                    if not chunk: state='DISCONNECTED'; break
                    for frame in decoder.feed(chunk):
                        if self.stop_event.is_set(): break
                        try: self._append(parse_tnc2(ax25_tnc2(frame)),'LOCAL_TNC_RECEIPT')
                        except (ValueError,UnicodeError):
                            with self.lock: self.rejected+=1
                else: state='STOPPED' if self.stop_event.is_set() else 'EXPIRED'
        except OSError: state='ERROR'; error='Local KISS TNC unavailable or disconnected'
        finally:
            with self.lock: self.state=state; self.error=error
    def stop(self):
        self.stop_event.set()
        with self.lock: thread=self.thread
        if thread: thread.join(3)
        return self.status()
    def clear(self):
        with self.lock: self.packets.clear(); self.rejected=0
        return self.status()
    def close(self):
        with self.lock: self.closed=True
        self.stop()
        with self.lock:
            return self.thread is None or not self.thread.is_alive()
