"""CLI behaviour tests (version, help, scan, threshold, decode)."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from baysoz_samplerproof.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_version_attributes_baysoz_labs(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "baysoz-samplerproof 1.0.0" in out
    assert "Baysöz Labs" in out
    assert "baysozlabs@proton.me" in out


def test_help_attributes_baysoz_labs(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "Baysöz Labs" in out
    assert "baysozlabs@proton.me" in out
    assert "consistent probability sampling" in out


def test_scan_clean_passes(capsys):
    code = main(["scan", str(FIXTURES / "clean.json")])
    assert code == 0
    assert "Summary: PASS" in capsys.readouterr().out


def test_scan_tampered_fails(capsys):
    code = main(["scan", str(FIXTURES / "tampered.json")])
    assert code == 1
    assert "Summary: FAIL" in capsys.readouterr().out


def test_scan_fail_on_none_overrides_exit(capsys):
    code = main(["scan", str(FIXTURES / "tampered.json"), "--fail-on", "none"])
    assert code == 0
    capsys.readouterr()


def test_scan_json_output_is_valid(capsys):
    code = main(["scan", str(FIXTURES / "tampered.json"), "--format", "json"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"]["passed"] is False


def test_scan_sarif_output_is_valid(capsys):
    code = main(["scan", str(FIXTURES / "tampered.json"), "--format", "sarif"])
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"] == "2.1.0"


def test_scan_reads_stdin(monkeypatch, capsys):
    document = json.dumps(
        [
            {
                "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
                "spanId": "00f067aa0ba902b7",
                "flags": 3,
                "tracestate": "ot=th:c;rv:e0000000000000",
            }
        ]
    )
    monkeypatch.setattr("sys.stdin", io.StringIO(document))
    code = main(["scan", "-", "--format", "json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["source"] == "<stdin>"


def test_scan_missing_file_returns_usage_error(capsys):
    code = main(["scan", str(FIXTURES / "does-not-exist.json")])
    assert code == 2
    assert "cannot read" in capsys.readouterr().err


def test_scan_invalid_document_returns_usage_error(tmp_path, capsys):
    path = tmp_path / "broken.json"
    path.write_text("{ not json", encoding="utf-8")
    code = main(["scan", str(path)])
    assert code == 2
    assert "invalid JSON" in capsys.readouterr().err


def test_threshold_one_in_text(capsys):
    code = main(["threshold", "--one-in", "4"])
    assert code == 0
    out = capsys.readouterr().out
    assert "th:c" in out
    assert "Baysöz Labs" in out


def test_threshold_one_in_json(capsys):
    code = main(["threshold", "--one-in", "4", "--format", "json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["threshold_hex"] == "c"
    assert payload["adjusted_count"] == pytest.approx(4.0)


def test_threshold_probability(capsys):
    code = main(["threshold", "--probability", "0.25", "--format", "json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["threshold_hex"] == "c"


def test_threshold_rejects_invalid_probability(capsys):
    code = main(["threshold", "--probability", "2"])
    assert code == 2
    assert "probability must be in" in capsys.readouterr().err


def test_decode_valid(capsys):
    code = main(["decode", "ot=th:c;rv:6e6d1a75832a2f"])
    assert code == 0
    out = capsys.readouterr().out
    assert "threshold" in out
    assert "rv:6e6d1a75832a2f" in out


def test_decode_json(capsys):
    code = main(["decode", "ot=th:c;rv:6e6d1a75832a2f", "--format", "json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["threshold"]["threshold_hex"] == "c"
    assert payload["randomness"]["value"] == 0x6E6D1A75832A2F


def test_decode_invalid_returns_one(capsys):
    code = main(["decode", "ot=th:ZZ"])
    assert code == 1
    assert "PS009" in capsys.readouterr().out


def test_no_command_returns_usage_error(capsys):
    code = main([])
    assert code == 2
    assert "usage" in capsys.readouterr().err.lower()
