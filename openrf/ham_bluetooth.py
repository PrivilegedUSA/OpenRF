"""Explicit, one-shot Benlink BLE readback of a user-selected paired radio.
No radio setting writes, audio, packet transmission, location query or auto-pairing.
Optional dependency; no import at server startup.
"""
from .request_errors import RequestValidationError
import asyncio
from datetime import datetime, timezone
import math
import re
import subprocess
import threading

_LOCK = threading.Lock()
_ADDRESS = re.compile(r'(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}')


def _paired(address):
    p = subprocess.run(['bluetoothctl', 'info', address], capture_output=True,
                       text=True, timeout=4, check=False)
    return p.returncode == 0 and bool(re.search(r'^\s*Paired:\s*yes\s*$', p.stdout, re.M))


def _factory(address):
    from benlink.command import CommandConnection
    return CommandConnection.new_ble(address)


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('Unexpected radio integer')
    return value


def _flag(value):
    if type(value) is not bool:
        raise ValueError('Unexpected radio flag')
    return value


def _frequency(value):
    # Benlink Channel.rx_freq is expressed in MHz.
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= 300000:
        raise ValueError('Unexpected reported frequency')
    return round(value * 1_000_000)


async def _read(address, factory):
    conn = factory(address)
    try:
        await asyncio.wait_for(conn.connect(), 8)
        info = await asyncio.wait_for(conn.get_device_info(), 3)
        if not _flag(info.supports_radio):
            raise ValueError('Device does not report radio support')
        status = await asyncio.wait_for(conn.get_status(), 3)
        channel_id = _integer(status.curr_ch_id, 0, 255)
        channel = await asyncio.wait_for(conn.get_channel(channel_id), 3)
        if _integer(channel.channel_id, 0, 255) != channel_id:
            raise ValueError('Channel mismatch')
        mode = channel.rx_mod
        if not isinstance(mode, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,24}', mode):
            raise ValueError('Invalid modulation')
        return {'vendor_id': _integer(info.vendor_id, 0, 65535),
                'product_id': _integer(info.product_id, 0, 65535),
                'firmware_version': _integer(info.firmware_version, 0, 2**32-1),
                'channel_id': channel_id, 'frequency_hz': _frequency(channel.rx_freq),
                'mode': mode, 'tx_reported': _flag(status.is_in_tx),
                'rx_reported': _flag(status.is_in_rx)}
    finally:
        # A failed connection may still need cleanup; don't hide a failed disconnect.
        await asyncio.wait_for(conn.disconnect(), 4)


def snapshot(body, paired=_paired, factory=_factory):
    if (not isinstance(body, dict) or set(body) != {'address', 'confirm_receive_only'}
            or body['confirm_receive_only'] is not True or not isinstance(body['address'], str)
            or not _ADDRESS.fullmatch(body['address'])):
        raise RequestValidationError('Enter a paired Linux Bluetooth address and confirm authorization and physical TX inhibit')
    base = {'state': 'unavailable', 'transmit_enabled': False,
            'source': 'Benlink BLE reported channel snapshot (not independently verified)'}
    if not _LOCK.acquire(blocking=False):
        return dict(base, state='busy', note='Another Bluetooth radio query is running.')
    try:
        address = body['address'].upper()
        if not paired(address):
            return dict(base, note='Radio is not reported paired by BlueZ. Pair it outside OpenRF first.')
        result = asyncio.run(_read(address, factory))
        base.update(result, state='reported')
    except ImportError:
        base['note'] = 'Optional Benlink dependency missing or incompatible.'
    except Exception:
        # External library/DBus errors may expose device identifiers; keep responses generic.
        base['note'] = 'Bluetooth radio query or disconnect failed. Check Linux Bluetooth, pairing, model and firmware.'
    finally:
        _LOCK.release()
    base['observed_utc'] = datetime.now(timezone.utc).isoformat()
    return base
