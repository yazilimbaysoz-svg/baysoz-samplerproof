"""baysoz-samplerproof — offline OpenTelemetry consistent-probability-sampling oracle.

Public API for validating tracestate ``th``/``rv`` encoding, verifying
``R >= T`` sampling decisions, and detecting cross-span tampering such as
mutated randomness, flipped random-trace-id flags and downstream threshold
regression.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

from .engine import (
    AnalysisResult,
    Finding,
    analyze_file,
    analyze_records,
    analyze_text,
)
from .model import DocumentError, Span, load_document
from .threshold import (
    MAX_ADJUSTED_COUNT,
    ThresholdError,
    decision,
    describe_threshold,
    format_threshold,
    parse_threshold_hex,
    probability_to_threshold,
    threshold_from_one_in,
    threshold_to_adjusted_count,
    threshold_to_probability,
)
from .tracestate import ParsedTraceState, parse_tracestate
from .version import ATTRIBUTION, AUTHOR, AUTHOR_EMAIL, PROJECT, __version__, version_string

__all__ = [
    "ATTRIBUTION",
    "AUTHOR",
    "AUTHOR_EMAIL",
    "AnalysisResult",
    "DocumentError",
    "Finding",
    "MAX_ADJUSTED_COUNT",
    "PROJECT",
    "ParsedTraceState",
    "Span",
    "ThresholdError",
    "__version__",
    "analyze_file",
    "analyze_records",
    "analyze_text",
    "decision",
    "describe_threshold",
    "format_threshold",
    "load_document",
    "parse_threshold_hex",
    "parse_tracestate",
    "probability_to_threshold",
    "threshold_from_one_in",
    "threshold_to_adjusted_count",
    "threshold_to_probability",
    "version_string",
]
