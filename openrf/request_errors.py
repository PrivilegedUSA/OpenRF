"""Explicit request rejection, separate from unexpected Python exceptions.

Only raise with application-authored, client-safe text. Never wrap an arbitrary
exception's message or include credentials, paths or user-provided values.
ValueError inheritance preserves existing non-HTTP callers' validation contract.
"""


class RequestValidationError(ValueError):
    """A known invalid request or rejected user operation."""


def request_int(value: str, message: str = 'Invalid integer parameter') -> int:
    """Translate conversion errors only; never catch faults from downstream work."""
    try:
        return int(value)
    except (ValueError, TypeError):
        raise RequestValidationError(message) from None
