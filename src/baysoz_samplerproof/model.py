"""Span model, document loading and single-span conformance analysis.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .codes import Violation
from .threshold import MAX_ADJUSTED_COUNT
from .traceid import (
    RANDOM_FLAG,
    SAMPLED_FLAG,
    is_random_trace_id,
    is_sampled,
    is_valid_span_id,
    is_valid_trace_id,
    trace_id_randomness,
)
from .tracestate import ParsedTraceState, parse_tracestate


class DocumentError(ValueError):
    """Raised when an input document is not a supported JSON shape."""


@dataclass
class Span:
    index: int
    trace_id: str
    span_id: str
    name: str
    flags: int
    tracestate_raw: str | None
    stage: str | None
    sequence: float | None
    parsed: ParsedTraceState
    violations: list[Violation] = field(default_factory=list)
    threshold: int | None = None
    effective_randomness: int | None = None
    randomness_source: str = "none"
    sampled: bool = False
    random_flag: bool = False
    expected_sampled: bool | None = None
    source_line: int = 1

    @property
    def label(self) -> str:
        if self.name:
            return self.name
        return self.span_id or f"span#{self.index}"

    def add(self, code: str, message: str, detail: str = "") -> None:
        self.violations.append(Violation(code, message, detail))


def _pick(record: dict[str, Any], *names: str) -> Any:
    for name in names:
        if name in record:
            return record[name]
    return None


def _parse_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    return None


def normalize_flags(record: dict[str, Any]) -> tuple[int, list[Violation]]:
    """Return ``(flags, violations)`` from an int, string, mapping or booleans."""
    problems: list[Violation] = []
    raw = _pick(record, "flags", "traceFlags", "trace_flags")
    if raw is None:
        sampled = _parse_bool(record.get("sampled"))
        random_flag = _parse_bool(record.get("random"))
        if sampled is None and random_flag is None:
            return 0, problems
        flags = 0
        if sampled:
            flags |= SAMPLED_FLAG
        if random_flag:
            flags |= RANDOM_FLAG
        return flags, problems
    if isinstance(raw, bool):
        return (SAMPLED_FLAG if raw else 0), problems
    if isinstance(raw, int):
        if raw < 0:
            problems.append(Violation("PS024", "negative flags value", str(raw)))
            return 0, problems
        return raw, problems
    if isinstance(raw, str):
        try:
            value = int(raw, 0)
        except ValueError:
            problems.append(Violation("PS024", "flags string is not an integer", raw))
            return 0, problems
        if value < 0:
            problems.append(Violation("PS024", "negative flags value", raw))
            return 0, problems
        return value, problems
    if isinstance(raw, dict):
        sampled = _parse_bool(raw.get("sampled"))
        random_flag = _parse_bool(raw.get("random"))
        if sampled is None and random_flag is None:
            problems.append(Violation("PS024", "flags mapping has no boolean bits", repr(raw)))
            return 0, problems
        flags = 0
        if sampled:
            flags |= SAMPLED_FLAG
        if random_flag:
            flags |= RANDOM_FLAG
        return flags, problems
    problems.append(Violation("PS024", "unsupported flags type", type(raw).__name__))
    return 0, problems


def _sequence(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def build_span(record: dict[str, Any], index: int, line: int = 1) -> Span:
    """Normalize one input record into a :class:`Span` and analyze it."""
    if not isinstance(record, dict):
        raise DocumentError(f"span #{index} is not a JSON object")
    trace_id = str(_pick(record, "traceId", "trace_id", "traceID") or "")
    span_id = str(_pick(record, "spanId", "span_id", "spanID") or "")
    name = str(record.get("name") or record.get("operation") or "")
    tracestate_raw = _pick(record, "tracestate", "traceState", "trace_state")
    if tracestate_raw is not None and not isinstance(tracestate_raw, str):
        tracestate_raw = json.dumps(tracestate_raw, sort_keys=True)
    stage = record.get("stage")
    stage = str(stage) if stage is not None else None
    sequence = _sequence(record.get("sequence"))

    flags, flag_problems = normalize_flags(record)
    parsed = parse_tracestate(tracestate_raw)
    span = Span(
        index=index,
        trace_id=trace_id,
        span_id=span_id,
        name=name,
        flags=flags,
        tracestate_raw=tracestate_raw if isinstance(tracestate_raw, str) else None,
        stage=stage,
        sequence=sequence,
        parsed=parsed,
        source_line=line,
    )
    span.violations.extend(flag_problems)
    span.violations.extend(parsed.violations)
    _analyze_span(span)
    return span


def _analyze_span(span: Span) -> None:
    span.sampled = is_sampled(span.flags)
    span.random_flag = is_random_trace_id(span.flags)
    span.threshold = span.parsed.threshold

    if not is_valid_trace_id(span.trace_id):
        span.add("PS012", "trace id is not 32 lowercase hex characters", span.trace_id)
    if span.span_id and not is_valid_span_id(span.span_id):
        span.add("PS013", "span id is not 16 lowercase hex characters", span.span_id)

    randomness = span.parsed.randomness
    if randomness is not None:
        span.effective_randomness = randomness
        span.randomness_source = "rv"
    else:
        derived = trace_id_randomness(span.trace_id)
        if derived is not None:
            span.effective_randomness = derived
            if span.random_flag:
                span.randomness_source = "traceid"
            else:
                span.randomness_source = "presumed"
                span.add(
                    "PS018",
                    "using TraceID randomness without the random-trace-id flag",
                    f"trace_id={span.trace_id}",
                )
        else:
            span.randomness_source = "none"

    if span.threshold is not None:
        if span.threshold >= MAX_ADJUSTED_COUNT:  # pragma: no cover - parser guarantees range
            span.add("PS009", "threshold outside 56-bit range", str(span.threshold))
        if span.effective_randomness is not None:
            span.expected_sampled = span.effective_randomness >= span.threshold
            if span.expected_sampled != span.sampled:
                span.add(
                    "PS016",
                    "sampled flag disagrees with R >= T",
                    (
                        f"sampled={str(span.sampled).lower()} "
                        f"R=0x{span.effective_randomness:014x} "
                        f"T=0x{span.threshold:014x}"
                    ),
                )
        else:
            span.add(
                "PS017",
                "threshold present but no randomness source is available",
                f"T=0x{span.threshold:014x}",
            )
    elif span.sampled:
        span.add(
            "PS014",
            "sampled span has no threshold (probability unknown)",
            f"source={span.randomness_source}",
        )

    if span.threshold is not None and not span.sampled:
        span.add(
            "PS015",
            "unsampled span carries a threshold",
            f"T=0x{span.threshold:014x}",
        )


def load_document(text: str) -> tuple[list[dict[str, Any]], str, dict[str, Any]]:
    """Parse a JSON document and return ``(records, mode, metadata)``."""
    try:
        document = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DocumentError(f"invalid JSON: {exc.msg} at line {exc.lineno}") from exc
    if isinstance(document, list):
        return document, "trace", {}
    if not isinstance(document, dict):
        raise DocumentError("document must be a JSON object or array")
    records = None
    for key in ("spans", "records", "checkpoints"):
        if key in document:
            records = document[key]
            break
    if records is None:
        raise DocumentError("document must contain one of: spans, records, checkpoints")
    if not isinstance(records, list):
        raise DocumentError("span collection must be a JSON array")
    mode = str(document.get("mode", "trace"))
    metadata = {
        "name": document.get("name"),
        "description": document.get("description"),
        "mode": mode,
    }
    return records, mode, metadata
