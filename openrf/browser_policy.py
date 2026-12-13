"""Explicit OS-owner settings for the private loopback browser service."""
from __future__ import annotations

import getpass
import os
import stat
import warnings
from pathlib import Path

from . import browser_password
from .local_auth import _runtime_fd, publish_token


def paths(password_file: Path) -> tuple[Path, Path]:
    return password_file.with_suffix('.pin.json'), password_file.with_suffix('.mode')


def _load_private_record(path: Path, default: bytes) -> bytes:
    try:
        directory = _runtime_fd(path.parent)
    except FileNotFoundError:
        return default
    try:
        try:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        except FileNotFoundError:
            return default
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 16:
                raise PermissionError('Browser mode record must be private and regular')
            value = stream.read(17)
        return value
    finally:
        os.close(directory)


def load_mode(path: Path) -> str:
    value = _load_private_record(path, b'personal\n')
    if value not in (b'personal\n', b'open\n'):
        raise ValueError('Invalid browser mode record; refusing fallback')
    return value.decode('ascii').strip()


def load_idle_minutes(path: Path) -> int:
    value = _load_private_record(path, b'10\n')
    if not value.endswith(b'\n') or not value[:-1].isdigit() or not 0 <= int(value[:-1]) <= 120:
        raise ValueError('Invalid browser idle timeout record; refusing fallback')
    return int(value[:-1])


def save_idle_minutes(path: Path, minutes: int) -> None:
    if type(minutes) is not int or not 0 <= minutes <= 120:
        raise ValueError('Invalid browser idle timeout')
    publish_token(path, str(minutes))


def save_mode(path: Path, mode: str) -> None:
    if mode not in ('personal', 'open'):
        raise ValueError('Unsupported browser mode')
    publish_token(path, mode)


def is_pin(value: str) -> bool:
    return 8 <= len(value) <= 10 and value.isascii() and value.isdigit()


def provision_pin(path: Path, pin: str):
    if not is_pin(pin) or len(set(pin)) < 3 or pin in '01234567890123456789' or pin in '98765432109876543210' or any(pin == (pin[:n] * (len(pin) // n)) for n in range(1, len(pin) // 2 + 1) if len(pin) % n == 0):
        raise ValueError('Choose an 8–10 digit PIN that is not a simple sequence or repeated pattern')
    return browser_password._provision_bytes(path, pin.encode('ascii'))


def prompt_pin(path: Path):
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        first = getpass.getpass('Choose an 8–10 digit local PIN: ')
        second = getpass.getpass('Confirm local PIN: ')
    if first != second:
        raise ValueError('PINs do not match')
    return provision_pin(path, first)


def clear_pin(path: Path) -> None:
    try:
        directory = _runtime_fd(path.parent)
    except FileNotFoundError:
        return
    try:
        try:
            os.unlink(path.name, dir_fd=directory)
        except FileNotFoundError:
            pass
    finally:
        os.close(directory)
