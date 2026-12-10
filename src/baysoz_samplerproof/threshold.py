"""Exact 56-bit rejection-threshold mathematics for consistent probability sampling.

The functions here implement the algorithms from the OpenTelemetry
``tracestate-probability-sampling`` specification. All arithmetic that affects a
sampling decision is performed on integers, so results are bit-for-bit
reproducible across platforms.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

from fractions import Fraction
from typing import Union

from .version import ATTRIBUTION

NumberLike = Union[int, float, str, Fraction]

MAX_ADJUSTED_COUNT = 1 << 56
MAX_HEX_DIGITS = 14
MAX_THRESHOLD = MAX_ADJUSTED_COUNT - 1


class ThresholdError(ValueError):
    """Raised when a value cannot represent a sampling threshold."""


def parse_threshold_hex(text: str) -> int:
    """Decode a ``th`` sub-value (1-14 lowercase hex digits) into a 56-bit int.

    Trailing zeros are implicit, matching the specification's rule that a value
    is right-padded to 14 digits before being parsed as an unsigned integer.
    """
    if not isinstance(text, str) or not text:
        raise ThresholdError("threshold must be a non-empty string")
    if len(text) > MAX_HEX_DIGITS:
        raise ThresholdError("threshold has more than 14 hex digits")
    if any(ch not in "0123456789abcdef" for ch in text):
        raise ThresholdError("threshold must contain only lowercase hex digits")
    return int(text + "0" * (MAX_HEX_DIGITS - len(text)), 16)


def format_threshold(value: int) -> str:
    """Encode a 56-bit integer threshold with trailing zeros removed."""
    if not isinstance(value, int):
        raise ThresholdError("threshold must be an integer")
    if value < 0 or value >= MAX_ADJUSTED_COUNT:
        raise ThresholdError("threshold is outside the 56-bit range")
    if value == 0:
        return "0"
    return f"{value:x}".rstrip("0") or "0"


def is_canonical_threshold(text: str) -> bool:
    """Return ``True`` when ``text`` decodes and round-trips unchanged."""
    try:
        return format_threshold(parse_threshold_hex(text)) == text
    except ThresholdError:
        return False


def _to_fraction(probability: NumberLike) -> Fraction:
    if isinstance(probability, Fraction):
        return probability
    if isinstance(probability, int):
        return Fraction(probability, 1)
    if isinstance(probability, str):
        try:
            return Fraction(probability)
        except (ValueError, ZeroDivisionError) as exc:  # pragma: no cover - defensive
            raise ThresholdError(f"invalid probability string: {probability!r}") from exc
    if isinstance(probability, float):
        return Fraction(probability).limit_denominator(10**12)
    raise ThresholdError(f"unsupported probability type: {type(probability)!r}")


def _round_half_up(value: Fraction) -> int:
    numerator = value.numerator * 2 + value.denominator
    return numerator // (2 * value.denominator)


def probability_to_threshold(probability: NumberLike) -> int:
    """Convert a sampling probability in ``[2**-56, 1]`` to an integer threshold.

    ``T = round((1 - p) * 2**56)`` with round-half-up, clamped to the valid
    56-bit range. Probability ``1`` yields ``0`` (keep everything); the zero
    probability is undefined by the specification and is rejected.
    """
    frac = _to_fraction(probability)
    if frac <= 0:
        raise ThresholdError("sampling probability must be greater than zero")
    if frac > 1:
        raise ThresholdError("sampling probability must not exceed one")
    if frac == 1:
        return 0
    value = _round_half_up((1 - frac) * MAX_ADJUSTED_COUNT)
    return max(0, min(MAX_THRESHOLD, value))


def threshold_from_one_in(count: int) -> int:
    """Return the canonical threshold for a ``1-in-count`` sampling ratio."""
    if not isinstance(count, int) or count < 1:
        raise ThresholdError("one-in count must be a positive integer")
    return probability_to_threshold(Fraction(1, count))


def threshold_to_probability(threshold: int) -> float:
    """Return the exact sampling probability encoded by ``threshold``."""
    if threshold < 0 or threshold >= MAX_ADJUSTED_COUNT:
        raise ThresholdError("threshold is outside the 56-bit range")
    return float(MAX_ADJUSTED_COUNT - threshold) / MAX_ADJUSTED_COUNT


def threshold_to_adjusted_count(threshold: int) -> float | None:
    """Return ``1 / probability`` (the adjusted count), or ``None`` when undefined."""
    if threshold < 0 or threshold >= MAX_ADJUSTED_COUNT:
        raise ThresholdError("threshold is outside the 56-bit range")
    if threshold == 0:
        return 1.0
    if threshold == MAX_THRESHOLD:
        return float(MAX_ADJUSTED_COUNT)
    return MAX_ADJUSTED_COUNT / float(MAX_ADJUSTED_COUNT - threshold)


def decision(randomness: int, threshold: int) -> bool:
    """Consistent sampling decision: keep when ``R >= T``."""
    if randomness < 0 or randomness >= MAX_ADJUSTED_COUNT:
        raise ThresholdError("randomness is outside the 56-bit range")
    if threshold < 0 or threshold >= MAX_ADJUSTED_COUNT:
        raise ThresholdError("threshold is outside the 56-bit range")
    return randomness >= threshold


def describe_threshold(threshold: int, precision: int = 6) -> dict[str, object]:
    """Return a serialisable description of a decoded threshold."""
    return {
        "threshold": threshold,
        "threshold_hex": format_threshold(threshold),
        "hex_right_padded": f"{threshold:014x}",
        "probability": round(threshold_to_probability(threshold), precision),
        "adjusted_count": threshold_to_adjusted_count(threshold),
        "attribution": ATTRIBUTION,
    }
