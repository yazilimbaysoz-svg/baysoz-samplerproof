"""Tests for deterministic text, JSON and SARIF renderers."""

from __future__ import annotations

import json
from pathlib import Path

from baysoz_samplerproof.engine import analyze_text
from baysoz_samplerproof.report import (
    render_json,
    render_sarif,
    render_text,
    summary_line,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return analyze_text((FIXTURES / name).read_text(encoding="utf-8"), source=name)


def test_text_report_has_attribution_and_summary():
    text = render_text(load("clean.json"))
    assert "Baysöz Labs" in text
    assert "baysozlabs@proton.me" in text
    assert "Summary: PASS" in text


def test_text_report_fails_on_errors():
    text = render_text(load("tampered.json"))
    assert "Summary: FAIL" in text
    assert "PS016" in text


def test_json_report_is_strictly_valid():
    payload = json.loads(render_json(load("tampered.json")))
    assert payload["tool"] == "baysoz-samplerproof"
    assert "baysozlabs@proton.me" in payload["attribution"]
    assert payload["verdict"]["passed"] is False
    assert payload["summary"]["errors"] > 0
    assert payload["summary"]["total"] == len(payload["findings"])
    for finding in payload["findings"]:
        assert {"rule", "severity", "message", "help_uri"} <= set(finding)


def test_json_verdict_passes_with_fail_on_none():
    payload = json.loads(render_json(load("tampered.json"), fail_on="none"))
    assert payload["verdict"]["passed"] is True


def test_sarif_report_shape_and_attribution():
    log = json.loads(render_sarif(load("tampered.json")))
    assert log["version"] == "2.1.0"
    assert "sarif-2.1.0" in log["$schema"]
    driver = log["runs"][0]["tool"]["driver"]
    assert driver["name"] == "baysoz-samplerproof"
    assert driver["organization"] == "Baysöz Labs"
    assert "baysozlabs@proton.me" in driver["fullName"]
    assert driver["informationUri"].startswith("https://github.com/")
    assert isinstance(log["runs"][0]["results"], list)
    assert log["runs"][0]["results"]


def test_sarif_results_reference_declared_rules_and_source():
    result = load("tampered.json")
    log = json.loads(render_sarif(result))
    rules = log["runs"][0]["tool"]["driver"]["rules"]
    rule_ids = [rule["id"] for rule in rules]
    for entry in log["runs"][0]["results"]:
        assert entry["ruleId"] in rule_ids
        assert entry["ruleIndex"] == rule_ids.index(entry["ruleId"])
        assert entry["level"] in {"error", "warning", "note"}
        location = entry["locations"][0]["physicalLocation"]
        assert location["artifactLocation"]["uri"] == "tampered.json"
        assert location["region"]["startLine"] >= 1


def test_sarif_empty_results_for_clean_document():
    log = json.loads(render_sarif(load("clean.json")))
    assert log["runs"][0]["results"] == []
    assert log["runs"][0]["invocations"][0]["executionSuccessful"] is True


def test_summary_line_thresholds():
    clean = load("clean.json")
    assert summary_line(clean, "error")[1] is True
    tampered = load("tampered.json")
    assert summary_line(tampered, "error")[1] is False
    assert summary_line(tampered, "none")[1] is True
