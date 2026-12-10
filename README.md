# baysoz-samplerproof

[![version](https://img.shields.io/badge/version-1.0.0-6f42c1)](https://github.com/yazilimbaysoz-svg/baysoz-samplerproof)
[![python](https://img.shields.io/badge/python-3.13%2B-blue)](https://www.python.org/)
[![tests](https://img.shields.io/badge/tests-83%20passing-brightgreen)](tests/)
[![ruff](https://img.shields.io/badge/ruff-E%2CF%2CW%2CS%2CB-000000)](https://docs.astral.sh/ruff/)
[![semgrep](https://img.shields.io/badge/semgrep-p%2Fdefault%20clean-1f6feb)](https://semgrep.dev/)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Baysöz Labs](https://img.shields.io/badge/Bays%C3%B6z%20Labs-baysozlabs%40proton.me-1f6feb)](mailto:baysozlabs@proton.me)

> **Offline OpenTelemetry consistent-probability-sampling conformance and adversarial tampering oracle** with deterministic text, JSON and SARIF 2.1.0 CI gates.
>
> Maintained by **Baysöz Labs** · <baysozlabs@proton.me> · https://github.com/yazilimbaysoz-svg

`baysoz-samplerproof` validates the `ot` tracestate entry used by OpenTelemetry
consistent probability sampling (`th` rejection threshold, `rv` explicit
randomness), verifies the `R >= T` decision for every span, and detects
cross-span tampering such as mutated randomness, flipped random-trace-id flags,
downstream threshold regression and revived dropped spans.

It has **zero runtime dependencies**, performs **no network I/O**, spawns no
subprocesses and never executes input.

## Why this exists

OpenTelemetry's consistent probability sampling specification is in
`[Development]`, and the pre-stabilisation cross-implementation audit is finding
real divergence: issue
[#5450](https://github.com/open-telemetry/opentelemetry-specification/issues/5450)
documents that **zero** SDK `ParentBased` implementations validate the threshold
and that PHP/Python and Java disagree on consistency checks. Inconsistent
sampling produces incomplete traces and corrupts span-to-metrics adjusted
counts. See [`docs/MARKET_RESEARCH.md`](docs/MARKET_RESEARCH.md) for the full
evidence trail mined from live GitHub search, issues and the existing Baysöz
Labs catalogue.

## Install

```bash
uv venv
uv pip install -e .
# development tools
uv pip install pytest ruff semgrep
```

The CLI entry point is `baysoz-samplerproof`; the library is
`baysoz_samplerproof`.

## Quick start

```bash
baysoz-samplerproof --version
baysoz-samplerproof scan tests/fixtures/clean.json
baysoz-samplerproof scan telemetry-snapshot.json --format sarif > samplerproof.sarif
baysoz-samplerproof decode "ot=th:c;rv:6e6d1a75832a2f"
baysoz-samplerproof threshold --one-in 100
```

### Real CLI output

```text
$ baysoz-samplerproof --version
baysoz-samplerproof 1.0.0 — Baysöz Labs <baysozlabs@proton.me>
```

```text
$ baysoz-samplerproof scan tests/fixtures/clean.json
baysoz-samplerproof 1.0.0 — Baysöz Labs <baysozlabs@proton.me>
Source: tests/fixtures/clean.json  Mode: pipeline
Spans: 3  Traces: 1  Findings: 0

No findings: consistent probability sampling conformance verified.

Summary: PASS — 0 error(s), 0 warning(s), 0 info
```

```text
$ baysoz-samplerproof scan tests/fixtures/tampered.json
baysoz-samplerproof 1.0.0 — Baysöz Labs <baysozlabs@proton.me>
Source: tests/fixtures/tampered.json  Mode: pipeline
Spans: 9  Traces: 6  Findings: 15

ERROR   PS019 random-flag-flip  span=tampered-downstream line=2
        random-trace-id flag flips within a trace
        detail: first=True current=False
        trace=0af7651916cd43dd8448eb211c80319c span_id=b7ad6b7169203332
ERROR   PS020 rv-mutated  span=tampered-downstream line=2
        explicit randomness value changes within a trace
        detail: first=0xe0000000000000 current=0xa0000000000000
        trace=0af7651916cd43dd8448eb211c80319c span_id=b7ad6b7169203332
ERROR   PS021 threshold-regression  span=tampered-downstream line=2
        downstream threshold regresses (probability increases)
        detail: upstream=th:c downstream=th:8
        ...
Summary: FAIL — 10 error(s), 4 warning(s), 1 info
```

```text
$ baysoz-samplerproof threshold --one-in 4
baysoz-samplerproof 1.0.0 — Baysöz Labs <baysozlabs@proton.me>
input:      {'one_in': 4}
threshold:  th:c  (54043195528445952)
probability: 0.25
adjusted:   4.0
```

## Architecture

```text
JSON / stdin
   │
   ▼
model.load_document ──► model.build_span
   │                         │
   │        tracestate.parse │ threshold arithmetic │ traceid flags
   │                         ▼
   │                 model._analyze_span   (PS001–PS018)
   │                         │
   │                 engine._cross_span    (PS019–PS023)
   │                         ▼
   └────────────────► report.render_text | render_json | render_sarif
```

* **Exact arithmetic** — `fractions.Fraction` and integers, round-half-up,
  never binary floating point for the threshold itself.
* **Deterministic** — findings sorted, no timestamps, stable JSON, byte-identical
  output.
* **Three formats** — text for humans, JSON for machines, SARIF 2.1.0 for code
  scanning.
* **Two modes** — `trace` (cross-signal invariants) and `pipeline` (downstream
  sampler contract).

Full design: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Rules

24 deterministic rules cover encoding, identity, decision and lineage:

| Range | Focus | Examples |
| --- | --- | --- |
| `PS001`–`PS011` | `ot` / `th` / `rv` encoding | duplicate keys, non-hex, non-canonical `th` |
| `PS012`–`PS024` | identity and flags | invalid TraceID/SpanID, unparsable flags |
| `PS014`–`PS018` | decision integrity | `R >= T` mismatch, unverifiable decision, migration risk |
| `PS019`–`PS023` | lineage integrity | mutated `rv`, flag flip, threshold regression, revived drop |

Full catalog: [`docs/RULES.md`](docs/RULES.md).

## Input format

```json
{
  "name": "checkout-pipeline",
  "mode": "pipeline",
  "spans": [
    {
      "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
      "spanId": "00f067aa0ba902b7",
      "name": "root",
      "flags": 3,
      "tracestate": "ot=th:c;rv:e0000000000000",
      "stage": "root",
      "sequence": 0
    }
  ]
}
```

`flags` may be an integer, numeric string, mapping
`{"sampled": true, "random": true}`, or top-level `sampled`/`random` booleans.
A bare `ot` sub-list such as `th:c;rv:...` is accepted in place of a full
tracestate header.

## Library API

```python
from baysoz_samplerproof import analyze_text, format_threshold, probability_to_threshold
from fractions import Fraction

result = analyze_text(open("snapshot.json", encoding="utf-8").read(), source="snapshot.json")
for finding in result.findings:
    print(finding.code, finding.severity, finding.message)

print(format_threshold(probability_to_threshold(Fraction(1, 4))))  # "c"
```

## CI integration

```yaml
- name: Sampling conformance gate
  run: |
    uv run baysoz-samplerproof scan telemetry-snapshot.json \
      --format sarif --fail-on error > samplerproof.sarif
```

Exit codes: `0` pass, `1` findings at/above `--fail-on`, `2` usage or input
error. The bundled workflow in [`.github/workflows/ci.yml`](.github/workflows/ci.yml)
runs tests, Ruff (`E,F,W,S,B`), Semgrep (`p/default`), the clean fixture and the
adversarial fixture, then uploads SARIF.

## Quality gates

```bash
uv venv && uv pip install -e . && uv pip install pytest
uv run pytest -q
ruff check --select E,F,W,S,B .
semgrep --config p/default --error .
```

* 83 tests passing
* Ruff `E,F,W,S,B`: clean
* Semgrep `p/default`: 0 findings
* Adversarial tribunal: clean fixture `PASS`, tampered fixture `FAIL` with the
  expected rule witnesses

## Compatibility

* Python 3.11, 3.12, 3.13 (CI runs 3.13)
* Linux, macOS and Windows
* GitHub code scanning via SARIF 2.1.0
* No runtime dependencies

## Security

See [`SECURITY.md`](SECURITY.md). Report vulnerabilities to
**baysozlabs@proton.me**.

## License

MIT © 2026 **Baysöz Labs** <baysozlabs@proton.me>. See [`LICENSE`](LICENSE).
Attribution to Baysöz Labs must be preserved in redistributions and derivative
works.

---

**Baysöz Labs** · <baysozlabs@proton.me> · https://github.com/yazilimbaysoz-svg
