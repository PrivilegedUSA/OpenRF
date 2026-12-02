"""Phase 3B: local, radio-disconnected AIOC bench validation only.

No HTTP routes, no automatic keying, no simultaneous PTT and audio.
The operator must physically disconnect all radio-side plugs; software cannot
verify isolation or guarantee release on power loss, kernel hang or SIGKILL.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import shutil
import signal
import stat
import struct
import subprocess
import sys
import time
import wave

from .ham_transceiver import inspect_interfaces

RATE = 48000
MAX_AUDIO = 5
HIDIOCGRAWINFO = 0x80084803  # Linux _IOR('H', 0x03, struct hidraw_devinfo)


def candidates(report):
    return [dict(usb_path=d['usb_path'], connection=d['connection'],
                 hid_nodes=list(d['hid_nodes']), audio_cards=list(d['audio_cards']))
            for d in report['interfaces'] if d['kind'] == 'aioc_descriptor'
            and d['usb_id'] == '1209:7388' and d['connection']]


def selected(inventory, path, connection):
    matches = [d for d in candidates(inventory()) if d['usb_path'] == path and d['connection'] == connection]
    if len(matches) != 1:
        raise ValueError('AIOC connection missing or changed; repeat inventory.')
    return matches[0]


def cm108_report(gpio, asserted):
    """Unnumbered CM108 GPIO output report, including report-ID prefix."""
    if type(gpio) is not int or not 1 <= gpio <= 4 or type(asserted) is not bool:
        raise ValueError('Explicit GPIO 1–4 and boolean level required.')
    mask = 1 << (gpio - 1)
    return bytes((0, 0, mask if asserted else 0, mask, 0))


def pulse(write, gpio, seconds, *, check=lambda: None, sleep=time.sleep, clock=time.monotonic):
    """Bounded command and best-effort release. A successful write is not PTT feedback."""
    if seconds not in (0.25, 0.5, 1.0):
        raise ValueError('Pulse must be 0.25, 0.5 or 1 second.')
    off = cm108_report(gpio, False)
    on = cm108_report(gpio, True)
    def send(report):
        if write(report) != len(report):
            raise OSError('Incomplete HID report')
    try:
        send(off)
        check()
        send(on)
        end = clock() + seconds
        while clock() < end:
            check()
            sleep(min(0.025, max(0, end - clock())))
    finally:
        # Always try on the same open handle, never reopen a reassigned node.
        try:
            send(off)
        except OSError as exc:
            raise OSError('PTT release NOT confirmed; disconnect adapter USB now.') from exc


def open_hid(node):
    fd = os.open('/dev/' + node, os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = bytearray(8)
        fcntl.ioctl(fd, HIDIOCGRAWINFO, info, True)
        bus, vid, pid = struct.unpack('=IHH', info)
        metadata = os.fstat(fd)
        sysdev = Path('/sys/class/hidraw') / node / 'dev'
        if (bus, vid, pid) != (3, 0x1209, 0x7388) or not stat.S_ISCHR(metadata.st_mode) or sysdev.read_text().strip() != f'{os.major(metadata.st_rdev)}:{os.minor(metadata.st_rdev)}':
            raise ValueError('Opened device does not match AIOC HID endpoint.')
        return fd
    except BaseException:
        os.close(fd)
        raise


def audio_sample(filename=None):
    """In-memory bounded mono PCM. No capture, recording, or radio keying."""
    if filename is None:
        return b''.join(struct.pack('<h', round(1000 * math.sin(2 * math.pi * 700 * i / RATE))) for i in range(RATE))
    with wave.open(str(filename), 'rb') as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (1, 2, RATE, 'NONE') or not 0 < wav.getnframes() <= MAX_AUDIO * RATE:
            raise ValueError('WAV must be mono 48 kHz signed 16-bit PCM, 1 frame to 5 seconds.')
        raw = wav.readframes(wav.getnframes())
        if len(raw) != wav.getnframes() * 2:
            raise ValueError('Incomplete WAV.')
    # Conservative amplitude cap; not a guarantee of analog output level.
    return b''.join(struct.pack('<h', max(-3000, min(3000, x[0]))) for x in struct.iter_unpack('<h', raw))


def playback_argv(device, card, pcm, lookup=shutil.which):
    if type(card) is not int or type(pcm) is not int or not any(c['card'] == f'card{card}' and pcm in c['playback_devices'] for c in device['audio_cards']):
        raise ValueError('Select an enumerated AIOC playback PCM.')
    tool = lookup('aplay')
    if not tool:
        raise ValueError('Install alsa-utils for isolated audio testing.')
    return [tool, '-q', '-D', f'plughw:{card},{pcm}', '-t', 'raw', '-f', 'S16_LE', '-c', '1', '-r', str(RATE)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list', help='Passive enumeration; no device opens')
    for name in ('ptt', 'audio'):
        p = sub.add_parser(name)
        p.add_argument('--usb-path', required=True)
        p.add_argument('--connection', required=True)
        p.add_argument('--isolated-adapter', action='store_true', help='Confirm every radio-side connector is physically unplugged')
        p.add_argument('--execute', action='store_true', help='Without this option only display the planned test')
        if name == 'ptt':
            p.add_argument('--hid', required=True)
            p.add_argument('--gpio', type=int, choices=range(1, 5), required=True)
            p.add_argument('--seconds', type=float, choices=(0.25, 0.5, 1.0), default=0.25)
        else:
            p.add_argument('--card', type=int, required=True)
            p.add_argument('--pcm', type=int, required=True)
            p.add_argument('--wav', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'list':
            print(json.dumps(candidates(inspect_interfaces()), indent=2))
            return 0
        def current():
            return selected(inspect_interfaces, args.usb_path, args.connection)
        device = current()
        if args.action == 'ptt':
            if args.hid not in device['hid_nodes']:
                raise ValueError('HID endpoint not associated with selected AIOC.')
            print(f'Isolated GPIO {args.gpio} pulse, {args.seconds}s; no RF or physical PTT feedback.')
        else:
            command = playback_argv(device, args.card, args.pcm)
            raw = audio_sample(args.wav)
            print(f'Isolated playback: {len(raw)/(2*RATE):.2f}s; no PTT commands.')
        if not args.execute:
            print('DRY RUN: no hardware opened.')
            return 0
        if not args.isolated_adapter or not sys.stdin.isatty():
            raise ValueError('Execution requires local interactive terminal and physically isolated adapter confirmation.')
        if input('Unplug ALL radio-side connectors. Type ISOLATED to continue: ') != 'ISOLATED':
            raise ValueError('Isolation not confirmed.')
        def interrupted(signum, frame):
            raise KeyboardInterrupt
        previous = signal.signal(signal.SIGTERM, interrupted)
        try:
            if args.action == 'ptt':
                def check():
                    if args.hid not in current()['hid_nodes']:
                        raise ValueError('HID endpoint changed.')
                check()
                fd = open_hid(args.hid)
                try:
                    check()
                    pulse(lambda data: os.write(fd, data), args.gpio, args.seconds, check=check)
                finally:
                    os.close(fd)
                print('Release report sent; verify actual output with bench instrument.')
            else:
                playback_argv(current(), args.card, args.pcm)
                subprocess.run(command, input=raw, timeout=MAX_AUDIO+3, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                playback_argv(current(), args.card, args.pcm)
                print('Playback process completed; verify analog output with bench instrument.')
        finally:
            signal.signal(signal.SIGTERM, previous)
        return 0
    except (OSError, ValueError, EOFError, KeyboardInterrupt, wave.Error, subprocess.SubprocessError) as exc:
        print(f'Bench test stopped: {exc or "interrupted"}. Keep radio disconnected; verify outputs are inactive.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
