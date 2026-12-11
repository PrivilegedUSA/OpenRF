"""Decode normalized SAE J1979 diagnostic payloads without device access.

The transport must remove headers, checksums, padding and ISO-TP framing.
Never guess a transport format or merge independent ECU responses.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from types import MappingProxyType
from typing import Callable


class WireFormat(str, Enum):
    CAN = "can"
    LEGACY = "legacy"


class Outcome(str, Enum):
    VALID = "valid"
    UNSUPPORTED = "unsupported"
    NO_DATA = "no_data"
    TIMEOUT = "timeout"
    MALFORMED = "malformed"
    ERROR = "error"
    PARTIAL = "partial"


@dataclass(frozen=True)
class Measurement:
    name: str
    value: float
    unit: str


@dataclass(frozen=True)
class Readiness:
    mil_on: bool
    reported_dtc_count: int
    compression_ignition: bool
    continuous_supported_bits: int
    continuous_incomplete_bits: int
    noncontinuous_supported_bits: int
    noncontinuous_incomplete_bits: int

    # Keep raw monitor bitmaps: naming/inspection policy belongs in a later layer.


@dataclass(frozen=True)
class TroubleCodes:
    category: str
    codes: tuple[str, ...]


@dataclass(frozen=True)
class SupportedPids:
    base: int
    pids: tuple[int, ...]


@dataclass(frozen=True)
class FreezeTrigger:
    code: str | None


@dataclass(frozen=True)
class Reply:
    outcome: Outcome
    value: Measurement | Readiness | TroubleCodes | SupportedPids | FreezeTrigger | None = None
    detail: str = ""
    negative_code: int | None = None


@dataclass(frozen=True)
class Transcript:
    outcome: Outcome
    replies: tuple[Reply, ...]


def _u16(data: bytes) -> int:
    return int.from_bytes(data, "big")


# Independent implementation of public PID definitions. No Android source copied.
_NUMERIC: dict[int, tuple[str, str, int, Callable[[bytes], float]]] = {
    0x04: ("Calculated engine load", "%", 1, lambda d: d[0] * 100 / 255),
    0x05: ("Engine coolant temperature", "°C", 1, lambda d: d[0] - 40),
    0x06: ("Short-term fuel trim bank 1", "%", 1, lambda d: d[0] * 100 / 128 - 100),
    0x07: ("Long-term fuel trim bank 1", "%", 1, lambda d: d[0] * 100 / 128 - 100),
    0x0B: ("Intake manifold absolute pressure", "kPa", 1, lambda d: d[0]),
    0x0C: ("Engine speed", "rpm", 2, lambda d: _u16(d) / 4),
    0x0D: ("Vehicle speed", "km/h", 1, lambda d: d[0]),
    0x0E: ("Timing advance", "°", 1, lambda d: d[0] / 2 - 64),
    0x0F: ("Intake air temperature", "°C", 1, lambda d: d[0] - 40),
    0x10: ("Mass air flow", "g/s", 2, lambda d: _u16(d) / 100),
    0x11: ("Absolute throttle position", "%", 1, lambda d: d[0] * 100 / 255),
    0x1F: ("Time since engine start", "s", 2, _u16),
    0x21: ("Distance with MIL on", "km", 2, _u16),
    0x2F: ("Fuel tank level input", "%", 1, lambda d: d[0] * 100 / 255),
    0x42: ("ECU supply voltage", "V", 2, lambda d: _u16(d) / 1000),
    0x46: ("Ambient air temperature", "°C", 1, lambda d: d[0] - 40),
}
NUMERIC_PIDS = MappingProxyType(_NUMERIC)
_SUPPORT_PAGES = frozenset(range(0, 0xE0, 0x20))
_DTC_MODES = MappingProxyType({3: "stored", 7: "pending", 10: "permanent"})
MAX_PAYLOAD = 512  # enough for 255 counted codes, plus service and count
MAX_TRANSCRIPT = 16384
MAX_LINES = 64


@dataclass(frozen=True)
class Request:
    """Only explicitly supported read services; no arbitrary command input."""
    mode: int
    pid: int | None = None

    def __post_init__(self) -> None:
        if type(self.mode) is not int or (self.pid is not None and type(self.pid) is not int):
            raise ValueError("Mode and PID must be integers")
        if self.mode in _DTC_MODES and self.pid is None:
            return
        if self.mode == 1 and self.pid in (_SUPPORT_PAGES | NUMERIC_PIDS.keys() | {1}):
            return
        if self.mode == 2 and self.pid in (_SUPPORT_PAGES | NUMERIC_PIDS.keys() | {2}):
            return
        raise ValueError("Unsupported read-only diagnostic request")

    def command(self) -> str:
        if self.pid is None:
            return f"{self.mode:02X}"
        return f"{self.mode:02X}{self.pid:02X}" + ("00" if self.mode == 2 else "")


def _bad(detail: str) -> Reply:
    return Reply(Outcome.MALFORMED, detail=detail)


def _dtc(pair: bytes) -> str | None:
    value = _u16(pair)
    if not value:
        return None
    return f"{'PCBU'[value >> 14]}{(value >> 12) & 3}{value & 0xFFF:03X}"


def _codes(request: Request, body: bytes, wire: WireFormat) -> Reply:
    if request.mode == 10 and wire is WireFormat.LEGACY:
        return Reply(Outcome.UNSUPPORTED, detail="Permanent DTC service requires CAN in this implementation")
    if wire is WireFormat.CAN:
        if not body or len(body) != 1 + 2 * body[0]:
            return _bad("DTC count does not match payload length")
        body = body[1:]
    elif not body or len(body) % 2:
        return _bad("Legacy DTC reply requires complete code pairs")
    codes: list[str] = []
    padding = False
    for offset in range(0, len(body), 2):
        code = _dtc(body[offset:offset + 2])
        if code is None:
            if wire is WireFormat.CAN:
                return _bad("Counted DTC contains zero placeholder")
            padding = True
        elif padding:
            return _bad("Nonzero DTC follows legacy padding")
        else:
            codes.append(code)
    return Reply(Outcome.VALID, TroubleCodes(_DTC_MODES[request.mode], tuple(codes)))


def decode_payload(request: Request, payload: bytes, wire: WireFormat) -> Reply:
    """One complete application-layer message, without transport metadata."""
    if type(request) is not Request or not isinstance(wire, WireFormat):
        raise ValueError("An allowlisted request and explicit wire format are required")
    if not isinstance(payload, bytes) or not 1 <= len(payload) <= MAX_PAYLOAD:
        return _bad("Missing or oversized payload")
    if payload[0] == 0x7F:
        if len(payload) != 3 or payload[1] != request.mode:
            return _bad("Mismatched negative response")
        code = payload[2]
        # Only explicit service/subfunction unsupported is interpreted as such.
        outcome = Outcome.UNSUPPORTED if code in (0x11, 0x12) else Outcome.ERROR
        return Reply(outcome, detail="ECU negative response", negative_code=code)
    if payload[0] != request.mode + 0x40:
        return _bad("Unexpected response service")
    if request.mode in _DTC_MODES:
        return _codes(request, payload[1:], wire)
    pid = request.pid
    assert pid is not None  # Request validation guarantees this for modes 01/02.
    prefix = bytes((request.mode + 0x40, pid))
    if request.mode == 2:
        prefix += b"\x00"
    if not payload.startswith(prefix):
        return _bad("Unexpected PID or freeze-frame number")
    data = payload[len(prefix):]
    if pid in _SUPPORT_PAGES:
        if len(data) != 4:
            return _bad("Invalid support bitmap length")
        mask = _u16(data)
        return Reply(Outcome.VALID, SupportedPids(pid, tuple(
            pid + offset + 1 for offset in range(32)
            if mask & (1 << (31 - offset)))))
    if request.mode == 1 and pid == 1:
        if len(data) != 4:
            return _bad("Invalid readiness payload length")
        a, b, c, d = data
        return Reply(Outcome.VALID, Readiness(bool(a & 0x80), a & 0x7F, bool(b & 8),
                                               b & 7, (b >> 4) & 7, c, d))
    if request.mode == 2 and pid == 2:
        if len(data) != 2:
            return _bad("Invalid freeze-frame trigger length")
        return Reply(Outcome.VALID, FreezeTrigger(_dtc(data)))
    name, unit, length, convert = NUMERIC_PIDS[pid]
    if len(data) != length:
        return _bad("Invalid measurement payload length")
    return Reply(Outcome.VALID, Measurement(name, float(convert(data)), unit))


_HEX_LINE = re.compile(r"(?:[0-9A-Fa-f]{2})(?:[ \t]*[0-9A-Fa-f]{2})*", re.ASCII)
_ERRORS = frozenset({"?", "STOPPED", "UNABLE TO CONNECT", "CAN ERROR", "BUS ERROR",
                     "BUS INIT: ERROR", "BUFFER FULL", "DATA ERROR", "RX ERROR"})


def decode_transcript(request: Request, text: str, wire: WireFormat) -> Transcript:
    """Decode a complete ELM-style prompt-delimited, already-normalized reply.

    Each data line must be one complete headerless payload. Numbered fragments,
    CAN frames, mixed headers and incomplete prompt sequences are not supported.
    A transport must not pass raw multiline frames into this function.
    """
    if type(request) is not Request or not isinstance(wire, WireFormat):
        raise ValueError("An allowlisted request and explicit wire format are required")
    def single(outcome: Outcome, detail: str) -> Transcript:
        return Transcript(outcome, (Reply(outcome, detail=detail),))
    if not isinstance(text, str) or len(text) > MAX_TRANSCRIPT or not text.isascii():
        return single(Outcome.MALFORMED, "Invalid or oversized transcript")
    if not text.strip():
        return single(Outcome.TIMEOUT, "No complete adapter reply")
    text = text.strip()
    if not text.endswith(">") or text.count(">") != 1:
        return single(Outcome.MALFORMED, "Missing or multiple adapter prompts")
    lines = [line.strip() for line in text[:-1].replace("\r", "\n").split("\n") if line.strip()]
    if len(lines) > MAX_LINES:
        return single(Outcome.MALFORMED, "Too many response lines")
    if lines and lines[0].upper().replace(" ", "") == request.command():
        lines.pop(0)
    replies: list[Reply] = []
    for line in lines:
        status = line.upper()
        if status == "NO DATA":
            replies.append(Reply(Outcome.NO_DATA, detail="Adapter reports no data"))
        elif status in _ERRORS:
            replies.append(Reply(Outcome.ERROR, detail=status))
        elif len(line) > MAX_PAYLOAD * 3 or not _HEX_LINE.fullmatch(line):
            replies.append(_bad("Unsupported response framing or text"))
        else:
            replies.append(decode_payload(request, bytes.fromhex(line), wire))
    if not replies:
        return single(Outcome.MALFORMED, "Prompt without diagnostic response")
    outcomes = {r.outcome for r in replies}
    if len(outcomes) == 1:
        outcome = replies[0].outcome
    elif Outcome.VALID in outcomes:
        outcome = Outcome.PARTIAL
    else:
        outcome = Outcome.ERROR
    return Transcript(outcome, tuple(replies))
