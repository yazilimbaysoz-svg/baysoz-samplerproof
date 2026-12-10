"""Unit tests for exact 56-bit threshold mathematics."""

from __future__ import annotations

from fractions import Fraction

import pytest

from baysoz_samplerproof.threshold import (
    MAX_ADJUSTED_COUNT,
    ThresholdError,
    decision,
    describe_threshold,
    format_threshold,
    is_canonical_threshold,
    parse_threshold_hex,
    probability_to_threshold,
    threshold_from_one_in,
    threshold_to_adjusted_count,
    threshold_to_probability,
)


@pytest.mark.parametrize(
    ("probability", "expected"),
    [
        (Fraction(1, 1), "0"),
        (Fraction(1, 2), "8"),
        (Fraction(1, 4), "c"),
        (Fraction(1, 8), "e"),
        (Fraction(1, 16), "f"),
    ],
)
def test_probability_to_threshold_known_values(probability, expected):
    assert format_threshold(probability_to_threshold(probability)) == expected


def test_one_in_helper_matches_probability():
    assert threshold_from_one_in(4) == probability_to_threshold(Fraction(1, 4))
    assert format_threshold(threshold_from_one_in(100)).startswith("fd70a")


def test_threshold_roundtrip():
    for value in (0, 0xC0000000000000, 0xFD70A400000000, 0xFFFFFFFFFFFFFF):
        text = format_threshold(value)
        assert parse_threshold_hex(text) == value
        assert is_canonical_threshold(text)


def test_parse_known_threshold():
    value = parse_threshold_hex("fd70a4")
    assert value == 0xFD70A400000000
    assert threshold_to_probability(value) == pytest.approx(0.01, abs=1e-6)


def test_threshold_zero_is_full_sampling():
    assert threshold_to_probability(0) == 1.0
    assert threshold_to_adjusted_count(0) == 1.0


def test_adjusted_count_inverse_probability():
    value = probability_to_threshold(Fraction(1, 4))
    assert threshold_to_adjusted_count(value) == pytest.approx(4.0)


def test_decision_boundary_is_inclusive():
    threshold = parse_threshold_hex("c")
    assert decision(threshold, threshold) is True
    assert decision(threshold - 1, threshold) is False
    assert decision(threshold + 1, threshold) is True


@pytest.mark.parametrize("text", ["", "g", "C", "0x8", "1" * 15, "f" * 15, " fd"])
def test_parse_threshold_rejects_invalid(text):
    with pytest.raises(ThresholdError):
        parse_threshold_hex(text)


def test_probability_bounds():
    with pytest.raises(ThresholdError):
        probability_to_threshold(Fraction(0, 1))
    with pytest.raises(ThresholdError):
        probability_to_threshold(Fraction(2, 1))


def test_format_rejects_out_of_range():
    with pytest.raises(ThresholdError):
        format_threshold(-1)
    with pytest.raises(ThresholdError):
        format_threshold(MAX_ADJUSTED_COUNT)


def test_noncanonical_threshold_detected():
    assert not is_canonical_threshold("c0")
    assert is_canonical_threshold("c")


def test_describe_threshold_reports_attribution():
    description = describe_threshold(parse_threshold_hex("c"))
    assert description["threshold_hex"] == "c"
    assert description["probability"] == 0.25
    assert description["adjusted_count"] == pytest.approx(4.0)
    assert "baysozlabs@proton.me" in str(description["attribution"])
