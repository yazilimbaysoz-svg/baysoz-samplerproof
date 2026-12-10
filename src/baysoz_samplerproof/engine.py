"""Analysis engine: single-span conformance plus cross-span trace invariants.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .codes import ERROR, INFO, RULES, WARNING, SEVERITY_ORDER
from .model import DocumentError, Span, build_span, load_document
from .threshold import format_threshold
from .version import ATTRIBUTION, PROJECT, __version__


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    title: str
    message: str
    detail: str
    span_index: int
    line: int
    trace_id: str
    span_id: str
    label: str
    help_uri: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.code,
            "severity": self.severity,
            "title": self.title,
            "message": self.message,
            "detail": self.detail,
            "span_index": self.span_index,
            "line": self.line,
            "trace_id": self.trace_id,
            "span_id": self.span_id,
            "span": self.label,
            "help_uri": self.help_uri,
        }


@dataclass
class AnalysisResult:
    source: str
    mode: str
    spans: list[Span]
    findings: list[Finding]
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def traces(self) -> int:
        return len({span.trace_id for span in self.spans if span.trace_id})

    def _count(self, severity: str) -> int:
        return sum(1 for finding in self.findings if finding.severity == severity)

    @property
    def errors(self) -> int:
        return self._count(ERROR)

    @property
    def warnings(self) -> int:
        return self._count(WARNING)

    @property
    def infos(self) -> int:
        return self._count(INFO)

    @property
    def total(self) -> int:
        return len(self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool": PROJECT,
            "version": __version__,
            "attribution": ATTRIBUTION,
            "source": self.source,
            "mode": self.mode,
            "metadata": self.metadata,
            "summary": {
                "spans": len(self.spans),
                "traces": self.traces,
                "total": self.total,
                "errors": self.errors,
                "warnings": self.warnings,
                "infos": self.infos,
            },
            "findings": [finding.to_dict() for finding in self.findings],
        }


def _finding(span: Span, code: str, message: str, detail: str = "") -> Finding:
    rule = RULES[code]
    return Finding(
        code=code,
        severity=rule.severity,
        title=rule.title,
        message=message,
        detail=detail,
        span_index=span.index,
        line=span.source_line,
        trace_id=span.trace_id,
        span_id=span.span_id,
        label=span.label,
        help_uri=rule.help_uri,
    )


def _group_by_trace(spans: Iterable[Span]) -> dict[str, list[Span]]:
    groups: dict[str, list[Span]] = {}
    for span in spans:
        if span.trace_id:
            groups.setdefault(span.trace_id, []).append(span)
    return groups


def _pipeline_order(group: list[Span]) -> list[Span]:
    return sorted(
        group,
        key=lambda span: (
            span.sequence if span.sequence is not None else float(span.index),
            span.index,
        ),
    )


def _cross_span_findings(spans: list[Span], mode: str) -> list[Finding]:
    findings: list[Finding] = []
    for _, group in _group_by_trace(spans).items():
        if len(group) < 2:
            continue

        baseline = next(
            (span for span in group if span.parsed.randomness is not None), None
        )
        if baseline is not None:
            baseline_rv = baseline.parsed.randomness
            for span in group:
                if span is baseline or span.parsed.randomness is None:
                    continue
                if span.parsed.randomness != baseline_rv:
                    findings.append(
                        _finding(
                            span,
                            "PS020",
                            "explicit randomness value changes within a trace",
                            (
                                f"first=0x{baseline_rv:014x} "
                                f"current=0x{span.parsed.randomness:014x}"
                            ),
                        )
                    )

        random_flags = {span.random_flag for span in group}
        if len(random_flags) > 1:
            baseline = group[0].random_flag
            for span in group[1:]:
                if span.random_flag != baseline:
                    findings.append(
                        _finding(
                            span,
                            "PS019",
                            "random-trace-id flag flips within a trace",
                            f"first={baseline} current={span.random_flag}",
                        )
                    )

        if mode != "pipeline":
            continue

        ordered = _pipeline_order(group)
        sequences = [span.sequence for span in group if span.sequence is not None]
        if len(sequences) == len(group) and sequences != sorted(sequences):
            for previous, current in zip(group, group[1:], strict=False):
                if (
                    previous.sequence is not None
                    and current.sequence is not None
                    and current.sequence < previous.sequence
                ):
                    findings.append(
                        _finding(
                            current,
                            "PS023",
                            "sampling stages are not ordered by sequence",
                            f"{previous.sequence} -> {current.sequence}",
                        )
                    )

        for previous, current in zip(ordered, ordered[1:], strict=False):
            if previous.parsed.randomness is not None and current.parsed.randomness is None:
                if current.threshold is not None:
                    findings.append(
                        _finding(
                            current,
                            "PS020",
                            "explicit randomness value was erased downstream",
                            f"upstream=0x{previous.parsed.randomness:014x}",
                        )
                    )
            if (
                previous.threshold is not None
                and current.threshold is not None
                and current.threshold < previous.threshold
            ):
                findings.append(
                    _finding(
                        current,
                        "PS021",
                        "downstream threshold regresses (probability increases)",
                        (
                            f"upstream=th:{format_threshold(previous.threshold)} "
                            f"downstream=th:{format_threshold(current.threshold)}"
                        ),
                    )
                )
            if not previous.sampled and current.sampled:
                findings.append(
                    _finding(
                        current,
                        "PS022",
                        "a downstream stage sampled a previously dropped span",
                        f"stage={current.stage or 'unknown'}",
                    )
                )
    return findings


def _sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(
        findings,
        key=lambda finding: (
            finding.span_index,
            -SEVERITY_ORDER[finding.severity],
            finding.code,
            finding.message,
        ),
    )


def analyze_records(
    records: list[dict[str, Any]],
    source: str = "<memory>",
    mode: str = "trace",
    metadata: dict[str, Any] | None = None,
) -> AnalysisResult:
    """Analyze already-decoded span records."""
    spans = [build_span(record, index, line=index + 1) for index, record in enumerate(records)]
    findings: list[Finding] = []
    for span in spans:
        for violation in span.violations:
            findings.append(_finding(span, violation.code, violation.message, violation.detail))
    findings.extend(_cross_span_findings(spans, mode))
    return AnalysisResult(
        source=source,
        mode=mode,
        spans=spans,
        findings=_sort_findings(findings),
        metadata=metadata or {},
    )


def analyze_text(text: str, source: str = "<memory>") -> AnalysisResult:
    """Analyze a JSON conformance document given as text."""
    records, mode, metadata = load_document(text)
    return analyze_records(records, source=source, mode=mode, metadata=metadata)


def analyze_file(path: str | Path) -> AnalysisResult:
    """Analyze a JSON conformance document loaded from disk."""
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise DocumentError(f"cannot read {file_path}: {exc}") from exc
    return analyze_text(text, source=str(file_path))
