# Baysöz Labs <baysozlabs@proton.me>
"""Unit tests for W3C tracestate and OpenTelemetry ot-entry parsing."""

from __future__ import annotations

import pytest

from baysoz_samplerproof.threshold import ThresholdError, format_threshold
from baysoz_samplerproof.tracestate import decode_threshold, parse_tracestate


def codes(parsed):
    return [violation.code for violation in parsed.violations]


def test_valid_ot_entry():
    parsed = parse_tracestate("ot=th:c;rv:6e6d1a75832a2f")
    assert parsed.ot_value == "th:c;rv:6e6d1a75832a2f"
    assert parsed.threshold == 0xC0000000000000
    assert parsed.randomness == 0x6E6D1A75832A2F
    assert parsed.violations == []
    assert parsed.has_threshold and parsed.has_randomness


def test_bare_ot_value_is_accepted():
    parsed = parse_tracestate("th:c;rv:6e6d1a75832a2f")
    assert parsed.ot_value == "th:c;rv:6e6d1a75832a2f"
    assert parsed.threshold is not None


def test_tracestate_with_other_vendors():
    parsed = parse_tracestate("vendor=abc,ot=th:c;rv:e0000000000000,other=1")
    assert parsed.ot_count == 1
    assert parsed.threshold == 0xC0000000000000
    assert parsed.violations == []


def test_none_and_empty():
    assert parse_tracestate(None).ot_value is None
    assert parse_tracestate("").violations == []


def test_noncanonical_threshold_warns_but_decodes():
    parsed = parse_tracestate("ot=th:c0")
    assert "PS010" in codes(parsed)
    assert parsed.threshold == 0xC0000000000000


def test_invalid_threshold_format():
    parsed = parse_tracestate("ot=th:FD70A4")
    assert "PS009" in codes(parsed)
    assert parsed.threshold is None


def test_invalid_randomness_format():
    parsed = parse_tracestate("ot=rv:xyz")
    assert "PS011" in codes(parsed)
    assert parsed.randomness is None


def test_duplicate_subkey():
    parsed = parse_tracestate("ot=th:c;th:8")
    assert "PS007" in codes(parsed)
    assert parsed.threshold == 0xC0000000000000
    assert parsed.duplicate_keys == ["th"]


def test_unknown_subkey():
    parsed = parse_tracestate("ot=th:c;zz:1")
    assert "PS008" in codes(parsed)
    assert parsed.unknown_keys == ["zz"]


def test_multiple_ot_entries():
    parsed = parse_tracestate("ot=th:c,ot=th:8")
    assert "PS002" in codes(parsed)
    assert parsed.ot_count == 2


def test_ot_value_too_long():
    parsed = parse_tracestate("ot=th:c;" + "a" * 300)
    assert "PS003" in codes(parsed)


def test_invalid_member_without_equals():
    parsed = parse_tracestate("ot=th:c,broken")
    assert "PS001" in codes(parsed)


def test_invalid_subkey_uppercase():
    parsed = parse_tracestate("ot=TH:c")
    assert "PS005" in codes(parsed)


def test_invalid_subvalue_character():
    parsed = parse_tracestate("ot=th:c$")
    assert "PS006" in codes(parsed)


def test_empty_member():
    parsed = parse_tracestate("ot=th:c;;rv:e0000000000000")
    assert "PS004" in codes(parsed)


def test_decode_threshold_wrapper():
    assert decode_threshold("c") == 0xC0000000000000
    assert format_threshold(decode_threshold("c")) == "c"
    with pytest.raises(ThresholdError):
        decode_threshold("NOPE")
