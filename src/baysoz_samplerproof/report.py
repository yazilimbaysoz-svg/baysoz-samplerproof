"""Deterministic text, JSON and SARIF 2.1.0 renderers.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

import json
from typing import Any

from .codes import ERROR, INFO, RULES, WARNING
from .engine import AnalysisResult, Finding
from .version import ATTRIBUTION, HOMEPAGE, PROJECT, __version__

_SARIF_LEVEL = {ERROR: "error", WARNING: "warning", INFO: "note"}
_SEVERITY_LABEL = {ERROR: "error", WARNING: "warning", INFO: "info"}


def summary_line(result: AnalysisResult, fail_on: str = "error") -> tuple[str, bool]:
    """Return ``(summary_text, failed)`` for the requested failure threshold."""
    counts = f"{result.errors} error(s), {result.warnings} warning(s), {result.infos} info"
    if fail_on == "none":
        passed = True
    elif fail_on == "warning":
        passed = result.errors == 0 and result.warnings == 0
    else:
        passed = result.errors == 0
    status = "PASS" if passed else "FAIL"
    return f"Summary: {status} — {counts}", passed


def render_text(result: AnalysisResult, fail_on: str = "error") -> str:
    """Render a human-readable, deterministic text report."""
    lines: list[str] = [
        f"{PROJECT} {__version__} — {ATTRIBUTION}",
        f"Source: {result.source}  Mode: {result.mode}",
        (
            f"Spans: {len(result.spans)}  Traces: {result.traces}  "
            f"Findings: {result.total}"
        ),
        "",
    ]
    if not result.findings:
        lines.append("No findings: consistent probability sampling conformance verified.")
    else:
        for finding in result.findings:
            lines.extend(_text_finding(finding))
    summary, _ = summary_line(result, fail_on)
    lines.extend(["", summary])
    return "\n".join(lines)


def _text_finding(finding: Finding) -> list[str]:
    header = (
        f"{finding.severity.upper():7} {finding.code} {finding.title}  "
        f"span={finding.label} line={finding.line}"
    )
    lines = [header, f"        {finding.message}"]
    if finding.detail:
        lines.append(f"        detail: {finding.detail}")
    location = f"        trace={finding.trace_id or '-'} span_id={finding.span_id or '-'}"
    lines.append(location)
    return lines


def render_json(result: AnalysisResult, fail_on: str = "error") -> str:
    """Render the machine-readable JSON report with a verdict block."""
    payload = result.to_dict()
    summary, passed = summary_line(result, fail_on)
    payload["verdict"] = {
        "fail_on": fail_on,
        "passed": passed,
        "summary": summary,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _artifact_uri(source: str) -> str:
    if not source or source.startswith("<"):
        return "stdin.json"
    return source


def render_sarif(result: AnalysisResult) -> str:
    """Render a strictly valid SARIF 2.1.0 log."""
    used_codes = sorted({finding.code for finding in result.findings})
    rules = []
    for code in used_codes:
        rule = RULES[code]
        rules.append(
            {
                "id": rule.code,
                "name": rule.title,
                "shortDescription": {"text": rule.description},
                "fullDescription": {"text": rule.description},
                "helpUri": rule.help_uri,
                "defaultConfiguration": {"level": _SARIF_LEVEL[rule.severity]},
            }
        )
    results = [
        _sarif_result(finding, used_codes.index(finding.code), result.source)
        for finding in result.findings
    ]
    payload: dict[str, Any] = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": PROJECT,
                        "fullName": f"{PROJECT} — {ATTRIBUTION}",
                        "version": __version__,
                        "semanticVersion": __version__,
                        "informationUri": HOMEPAGE,
                        "organization": "Baysöz Labs",
                        "rules": rules,
                    }
                },
                "automationDetails": {"id": f"{PROJECT}/conformance"},
                "results": results,
                "invocations": [
                    {
                        "executionSuccessful": result.errors == 0,
                        "commandLine": PROJECT,
                    }
                ],
            }
        ],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def _sarif_result(finding: Finding, rule_index: int, source: str) -> dict[str, Any]:
    return {
        "ruleId": finding.code,
        "ruleIndex": rule_index,
        "level": _SARIF_LEVEL[finding.severity],
        "message": {
            "text": f"{finding.message}"
            + (f" ({finding.detail})" if finding.detail else "")
        },
        "locations": [
            {
                "physicalLocation": {
                    "artifactLocation": {"uri": _artifact_uri(source)},
                    "region": {"startLine": max(1, finding.line), "startColumn": 1},
                },
                "logicalLocations": [
                    {
                        "name": finding.label,
                        "fullyQualifiedName": f"trace:{finding.trace_id}/span:{finding.span_id}",
                    }
                ],
            }
        ],
        "properties": {
            "severity": _SEVERITY_LABEL[finding.severity],
            "span_index": finding.span_index,
            "trace_id": finding.trace_id,
            "span_id": finding.span_id,
            "detail": finding.detail,
        },
    }
