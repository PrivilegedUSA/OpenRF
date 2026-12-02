"""Phase 1: passive Linux radio-interface inventory and driver registry.

Only sysfs metadata is read. Never open tty, HID or audio device nodes: even
opening a serial port can change modem-control lines and key some radios.
USB descriptors are hints, not authenticated identity or proof of a radio.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shutil


@dataclass(frozen=True)
class DriverProfile:
    id: str
    label: str
    transport: str
    stage: str
    guidance: str


DRIVERS = (
    DriverProfile('rtl_sdr', 'RTL-SDR receiver', 'rtl_fm', 'receive_samples',
                  'Use Radio Receiver for existing bounded audio samples.'),
    DriverProfile('aioc', 'AIOC / Baofeng', 'USB audio + control', 'receive_audio_test',
                  'Select an enumerated capture input for a short receive sample; attached radio, firmware and PTT are not verified.'),
    DriverProfile('digirig', 'DigiRig / external radio', 'USB audio + serial', 'receive_audio_candidate',
                  'Generic audio and serial chips are not unique to DigiRig. Confirm the exact interface and cable manually.'),
    DriverProfile('native', 'Internal VHF/UHF transceiver', 'SA818S USB UART (bench)', 'receive_configuration_bench',
                  'Separate VHF/UHF module variants; local CLI handshake and RX configuration only. Physical RX inhibit required. No live native audio or PTT.'),
    DriverProfile('hamlib', 'CAT-controlled external radio', 'Hamlib', 'read_only_cat_snapshot',
                  'Read frequency, mode and reported PTT from a separately configured local rigctld. No tuning or transmit control.'),
)

HEX = re.compile(r'[0-9a-fA-F]{4}\Z')
USB_NODE = re.compile(r'\d{1,3}-\d{1,3}(?:\.\d{1,3}){0,8}\Z')
TTY = re.compile(r'tty(?:ACM|USB)\d{1,4}\Z')
CARD = re.compile(r'card\d{1,4}\Z')
PCM = re.compile(r'pcmC(\d{1,4})D(\d{1,4})([cp])\Z')
HID = re.compile(r'hidraw\d{1,4}\Z')


def read_attr(path: Path) -> str:
    try:
        with path.open('r', encoding='utf-8', errors='replace') as stream:
            return ''.join(c for c in stream.read(128).strip() if c.isprintable())
    except (OSError, ValueError):
        return ''


def entries(path: Path, pattern: re.Pattern) -> list[Path]:
    try:
        return sorted(p for p in path.iterdir() if pattern.fullmatch(p.name))[:256]
    except OSError:
        return []


def usb_parent(path: Path, devices: dict[Path, dict]) -> dict | None:
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    for ancestor in (resolved, *resolved.parents):
        if ancestor in devices:
            return devices[ancestor]
    return None


def inspect_interfaces(sys_root: Path = Path('/sys'), lookup=shutil.which) -> dict:
    root = sys_root / 'bus/usb/devices'
    devices = {}
    for path in entries(root, USB_NODE):
        vendor, product = read_attr(path/'idVendor'), read_attr(path/'idProduct')
        if not HEX.fullmatch(vendor) or not HEX.fullmatch(product):
            continue
        try:
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        ident = f'{vendor.lower()}:{product.lower()}'
        kind = ('aioc_descriptor' if ident == '1209:7388' else
                'generic_serial_candidate' if ident == '10c4:ea60' else
                'generic_audio_candidate' if ident == '0d8c:013c' else 'other_usb')
        bus, dev = read_attr(path/'busnum'), read_attr(path/'devnum')
        connection = f'{ident}/{bus}/{dev}' if re.fullmatch(r'[0-9]{1,4}', bus) and re.fullmatch(r'[0-9]{1,4}', dev) else None
        devices[resolved] = {'usb_path': path.name, 'usb_id': ident, 'connection': connection,
                             'description': read_attr(path/'product'), 'kind': kind,
                             'serial_ports': [], 'audio_cards': [], 'hid_nodes': []}
    for subdir, pattern, key in [('tty', TTY, 'serial_ports'), ('hidraw', HID, 'hid_nodes')]:
        for path in entries(sys_root/'class'/subdir, pattern):
            parent = usb_parent(path/'device', devices)
            if parent is not None:
                parent[key].append(path.name)
    sound = sys_root/'class/sound'
    pcms = [PCM.fullmatch(p.name) for p in entries(sound, PCM)]
    for path in entries(sound, CARD):
        parent = usb_parent(path/'device', devices)
        if parent is not None:
            number = path.name[4:]
            parent['audio_cards'].append({'card': path.name,
                'capture_devices': [int(m[2]) for m in pcms if m[1] == number and m[3] == 'c'],
                'playback_devices': [int(m[2]) for m in pcms if m[1] == number and m[3] == 'p']})
    candidates = [d for d in devices.values() if d['kind'] != 'other_usb' or d['audio_cards'] or d['serial_ports']]
    for item in candidates:
        if item['kind'] == 'other_usb' and item['serial_ports'] and not item['audio_cards']:
            item['kind'] = 'generic_serial_candidate'
    # No descriptor, endpoint count or executable can establish transmit safety.
    for item in candidates:
        item['radio_verified'] = False
        item['ptt_verified'] = False
    return {'drivers': [vars(p) for p in DRIVERS], 'interfaces': candidates,
            'inventory_available': root.is_dir(), 'rtl_fm_available': bool(lookup('rtl_fm')),
            'hamlib_available': bool(lookup('rigctl')), 'transmit_enabled': False,
            'transmit_supported': False, 'transmit_state': 'LOCKED',
            'audio_routing_supported': False, 'arecord_available': bool(lookup('arecord')), 'radio_verified': False,
            'note': 'Passive inventory only. No device nodes opened by inspection; separate explicit receive test available.'}


def receive_inputs(report: dict) -> list[dict]:
    """Only explicit AIOC or generic radio-audio candidates; never pair serial."""
    result = []
    for item in report['interfaces']:
        if item['kind'] not in ('aioc_descriptor', 'generic_audio_candidate') or not item.get('connection'):
            continue
        for card in item['audio_cards']:
            for pcm in card['capture_devices']:
                result.append({'driver': 'aioc' if item['kind'] == 'aioc_descriptor' else 'digirig',
                               'usb_path': item['usb_path'], 'connection': item['connection'],
                               'card': int(card['card'][4:]), 'pcm': pcm})
    return result
