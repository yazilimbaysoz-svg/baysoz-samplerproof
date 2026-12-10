# Baysöz Labs <baysozlabs@proton.me>
"""Integration tests for the analysis engine and cross-span invariants."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from baysoz_samplerproof.engine import analyze_records, analyze_text
from baysoz_samplerproof.model import DocumentError

FIXTURES = Path(__file__).parent / "fixtures"


def rule_codes(result):
    return {finding.code for finding in result.findings}


def test_clean_pipeline_has_no_findings():
    text = (FIXTURES / "clean.json").read_text(encoding="utf-8")
    result = analyze_text(text, source="clean.json")
    assert result.findings == []
    assert result.mode == "pipeline"
    assert result.traces == 1
    assert len(result.spans) == 3


def test_tampered_fixture_exercises_adversarial_rules():
    text = (FIXTURES / "tampered.json").read_text(encoding="utf-8")
    result = analyze_text(text, source="tampered.json")
    found = rule_codes(result)
    expected = {
        "PS007",
        "PS008",
        "PS009",
        "PS010",
        "PS012",
        "PS014",
        "PS015",
        "PS016",
        "PS018",
        "PS019",
        "PS020",
        "PS021",
        "PS022",
    }
    assert expected <= found
    assert result.errors > 0


def _span(**overrides):
    record = {
        "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
        "spanId": "00f067aa0ba902b7",
        "flags": 3,
        "tracestate": "ot=th:c;rv:e0000000000000",
    }
    record.update(overrides)
    return record


def test_inconsistent_decision_detected():
    result = analyze_records(
        [_span(flags=1, tracestate="ot=th:fd70a4;rv:0a000000000000")]
    )
    assert "PS016" in rule_codes(result)


def test_sampled_without_threshold_is_informational():
    result = analyze_records([_span(tracestate="")])
    codes = rule_codes(result)
    assert "PS014" in codes
    finding = next(f for f in result.findings if f.code == "PS014")
    assert finding.severity == "info"


def test_unsampled_with_threshold_is_warning():
    result = analyze_records([_span(flags=0)])
    finding = next(f for f in result.findings if f.code == "PS015")
    assert finding.severity == "warning"


def test_traceid_randomness_presumption():
    result = analyze_records([_span(flags=1, tracestate="ot=th:c")])
    assert "PS018" in rule_codes(result)


def test_random_flag_flip_and_rv_mutation():
    first = _span()
    second = _span(
        spanId="a1b2c3d4e5f60718",
        flags=1,
        tracestate="ot=th:c;rv:a0000000000000",
    )
    result = analyze_records([first, second])
    codes = rule_codes(result)
    assert "PS019" in codes
    assert "PS020" in codes


def test_threshold_regression_only_in_pipeline_mode():
    first = _span()
    second = _span(spanId="a1b2c3d4e5f60718", tracestate="ot=th:8;rv:e0000000000000")
    trace_mode = analyze_records([first, second], mode="trace")
    assert "PS021" not in rule_codes(trace_mode)
    pipeline_mode = analyze_records([first, second], mode="pipeline")
    assert "PS021" in rule_codes(pipeline_mode)


def test_downstream_equalizing_threshold_is_allowed():
    first = _span()
    second = _span(spanId="a1b2c3d4e5f60718", tracestate="ot=th:e;rv:e0000000000000")
    result = analyze_records([first, second], mode="pipeline")
    assert "PS021" not in rule_codes(result)


def test_dropped_span_revived_downstream():
    dropped = _span(flags=0, tracestate="ot=th:c;rv:0a000000000000")
    revived = _span(
        spanId="a1b2c3d4e5f60718",
        flags=1,
        tracestate="ot=th:c;rv:0a000000000000",
    )
    result = analyze_records([dropped, revived], mode="pipeline")
    assert "PS022" in rule_codes(result)


def test_stage_order_warning():
    late = _span(sequence=5)
    early = _span(sequence=1, spanId="a1b2c3d4e5f60718")
    result = analyze_records([late, early], mode="pipeline")
    assert "PS023" in rule_codes(result)


def test_flags_mapping_and_sampled_boolean():
    result = analyze_records(
        [
            {
                "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
                "spanId": "00f067aa0ba902b7",
                "flags": {"sampled": True, "random": True},
                "tracestate": "ot=th:c;rv:e0000000000000",
            },
            {
                "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
                "spanId": "a1b2c3d4e5f60718",
                "sampled": True,
                "random": True,
                "tracestate": "ot=th:c;rv:e0000000000000",
            },
        ]
    )
    assert "PS016" not in rule_codes(result)


def test_invalid_flags_reports_warning():
    result = analyze_records([_span(flags="not-an-int")])
    assert "PS024" in rule_codes(result)


def test_invalid_traceid_and_spanid():
    result = analyze_records([_span(traceId="zz", spanId="short")])
    codes = rule_codes(result)
    assert "PS012" in codes
    assert "PS013" in codes


def test_empty_document_list_is_valid():
    result = analyze_text("[]")
    assert result.findings == []
    assert result.traces == 0


def test_bad_json_raises_document_error():
    with pytest.raises(DocumentError):
        analyze_text("{")


def test_missing_collection_raises_document_error():
    with pytest.raises(DocumentError):
        analyze_text(json.dumps({"nope": []}))


def test_non_object_span_raises_document_error():
    with pytest.raises(DocumentError):
        analyze_text(json.dumps([1, 2, 3]))


def test_top_level_array_uses_trace_mode():
    result = analyze_text(json.dumps([_span()]))
    assert result.mode == "trace"
    assert result.traces == 1
