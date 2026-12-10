"""TraceID and trace-flag helpers.

W3C Trace Context Level 2 defines two low bits of the 8-bit trace-flags field
reserved for Trace Context: bit 0 (``0x01``) is the sampled flag and bit 1
(``0x02``) is the random-trace-id flag. The least-significant 56 bits of the
TraceID (the trailing 14 hex digits) act as the default randomness source.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

import re

from .threshold import MAX_ADJUSTED_COUNT

SAMPLED_FLAG = 0x01
RANDOM_FLAG = 0x02

_TRACE_ID = re.compile(r"^[0-9a-f]{32}$")
_SPAN_ID = re.compile(r"^[0-9a-f]{16}$")


def is_valid_trace_id(trace_id: str) -> bool:
    """Return ``True`` for 32 lowercase hex characters that are not all zero."""
    return bool(_TRACE_ID.match(trace_id)) and trace_id != "0" * 32


def is_valid_span_id(span_id: str) -> bool:
    """Return ``True`` for 16 lowercase hex characters that are not all zero."""
    return bool(_SPAN_ID.match(span_id)) and span_id != "0" * 16


def trace_id_randomness(trace_id: str) -> int | None:
    """Return the low 56 bits of a valid TraceID, or ``None`` when invalid."""
    if not is_valid_trace_id(trace_id):
        return None
    return int(trace_id[-14:], 16)


def is_sampled(flags: int) -> bool:
    return bool(flags & SAMPLED_FLAG)


def is_random_trace_id(flags: int) -> bool:
    return bool(flags & RANDOM_FLAG)


def describe_flags(flags: int) -> dict[str, object]:
    return {
        "raw": flags,
        "sampled": is_sampled(flags),
        "random": is_random_trace_id(flags),
        "unsupported_bits": flags & ~(SAMPLED_FLAG | RANDOM_FLAG),
    }


def randomness_is_56_bit(value: int) -> bool:
    return 0 <= value < MAX_ADJUSTED_COUNT
