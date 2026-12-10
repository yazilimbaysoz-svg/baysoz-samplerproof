"""Parsing and validation of W3C tracestate and the OpenTelemetry ``ot`` entry.

The OpenTelemetry TraceState ``ot`` entry is a semicolon-separated sub-list of
``key:value`` pairs. Consistent probability sampling defines two sub-keys:

* ``th`` — rejection threshold, 1-14 lowercase hex digits, trailing zeros
  implicit (right-padded to 14 digits before decoding).
* ``rv`` — explicit randomness value, exactly 14 lowercase hex digits.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .codes import Violation
from .threshold import ThresholdError, format_threshold, parse_threshold_hex

OT_KEY = "ot"
KNOWN_SUBKEYS = ("th", "rv")
MAX_VALUE_LENGTH = 256

_MEMBER_KEY = re.compile(r"^[a-z][a-z0-9_\-*/]{0,255}$")
_SUBKEY = re.compile(r"^[a-z][a-z0-9]*$")
_SUBVALUE = re.compile(r"^[A-Za-z0-9._\-]*$")
_TH_HEX = re.compile(r"^[0-9a-f]{1,14}$")
_RV_HEX = re.compile(r"^[0-9a-f]{14}$")


@dataclass
class ParsedTraceState:
    """Structured result of parsing one tracestate field."""

    raw: str = ""
    ot_value: str | None = None
    ot_count: int = 0
    members: dict[str, str] = field(default_factory=dict)
    member_order: list[str] = field(default_factory=list)
    duplicate_keys: list[str] = field(default_factory=list)
    unknown_keys: list[str] = field(default_factory=list)
    threshold: int | None = None
    randomness: int | None = None
    violations: list[Violation] = field(default_factory=list)

    @property
    def has_threshold(self) -> bool:
        return "th" in self.members

    @property
    def has_randomness(self) -> bool:
        return "rv" in self.members

    def add(self, code: str, message: str, detail: str = "") -> None:
        self.violations.append(Violation(code, message, detail))


def _split_top_level(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",")]


def _parse_members(value: str, parsed: ParsedTraceState) -> None:
    for member in value.split(";"):
        member = member.strip()
        if not member:
            parsed.add("PS004", "empty ot sub-list member", value)
            continue
        if ":" not in member:
            parsed.add("PS004", "ot member is not a key:value pair", member)
            continue
        key, sub_value = member.split(":", 1)
        if not _SUBKEY.match(key):
            parsed.add("PS005", "invalid ot sub-key", member)
            continue
        if not _SUBVALUE.match(sub_value):
            parsed.add("PS006", "invalid ot sub-value", member)
            continue
        if key in parsed.members:
            if key not in parsed.duplicate_keys:
                parsed.duplicate_keys.append(key)
            parsed.add("PS007", "duplicate ot sub-key", key)
            continue
        parsed.members[key] = sub_value
        parsed.member_order.append(key)
        if key not in KNOWN_SUBKEYS and key not in parsed.unknown_keys:
            parsed.unknown_keys.append(key)
            parsed.add("PS008", "unknown ot sub-key", key)


def parse_tracestate(raw: str | None) -> ParsedTraceState:
    """Parse a tracestate header, a bare ``ot`` value, or ``None``/empty."""
    parsed = ParsedTraceState()
    if raw is None:
        return parsed
    if not isinstance(raw, str):
        parsed.add("PS001", "tracestate must be a string", repr(raw))
        return parsed
    parsed.raw = raw
    text = raw.strip()
    if not text:
        return parsed

    if "=" not in text and ":" in text:
        entries = [OT_KEY + "=" + text]
    else:
        entries = _split_top_level(text)

    ot_values: list[str] = []
    for entry in entries:
        if not entry:
            parsed.add("PS001", "empty tracestate list member", raw)
            continue
        if "=" not in entry:
            parsed.add("PS001", "tracestate member is not a key=value pair", entry)
            continue
        key, value = entry.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not _MEMBER_KEY.match(key):
            parsed.add("PS001", "invalid tracestate member key", entry)
            continue
        if key == OT_KEY:
            ot_values.append(value)

    parsed.ot_count = len(ot_values)
    if parsed.ot_count == 0:
        return parsed
    if parsed.ot_count > 1:
        parsed.add("PS002", "multiple ot entries in tracestate", text)

    parsed.ot_value = ot_values[0]
    if len(parsed.ot_value) > MAX_VALUE_LENGTH:
        parsed.add(
            "PS003",
            "ot value exceeds 256 characters",
            f"length={len(parsed.ot_value)}",
        )
    _parse_members(parsed.ot_value, parsed)

    th_text = parsed.members.get("th")
    if th_text is not None:
        if not _TH_HEX.match(th_text):
            parsed.add("PS009", "th is not 1-14 lowercase hex digits", th_text)
        else:
            parsed.threshold = parse_threshold_hex(th_text)
            if format_threshold(parsed.threshold) != th_text:
                parsed.add("PS010", "th is not in canonical form", th_text)

    rv_text = parsed.members.get("rv")
    if rv_text is not None:
        if not _RV_HEX.match(rv_text):
            parsed.add("PS011", "rv is not 14 lowercase hex digits", rv_text)
        else:
            parsed.randomness = int(rv_text, 16)

    return parsed


def decode_threshold(text: str) -> int:
    """Decode a ``th`` value, raising :class:`ThresholdError` when invalid."""
    if not _TH_HEX.match(text):
        raise ThresholdError("th is not 1-14 lowercase hex digits")
    return parse_threshold_hex(text)
