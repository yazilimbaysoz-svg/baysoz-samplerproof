# Architecture — baysoz-samplerproof

**Owner:** Baysöz Labs <baysozlabs@proton.me>

## 1. Overview

`baysoz-samplerproof` is a deterministic, offline oracle for OpenTelemetry
consistent probability sampling. It ingests a JSON document of span/checkpoint
records, validates the tracestate `ot` encoding, verifies the `R >= T` decision,
reconstructs sampling pipelines, and emits findings as text, JSON or SARIF 2.1.0.

The tool has **no runtime dependencies**, performs **no network I/O**, spawns no
subprocesses and never executes input. It is safe to run on adversarial span
exports in CI.

## 2. Component map

```text
                 +----------------------------+
  JSON / stdin ->| model.load_document        |
                 | model.build_span           |
                 +-------------+--------------+
                               |
                     +---------v----------+
                     | tracestate.parse   |  ot / th / rv validation
                     | threshold.parse    |  exact 56-bit arithmetic
                     | traceid.*          |  TraceID + trace flags
                     +---------+----------+
                               |
                     +---------v----------+
                     | model._analyze_span|  PS001-PS018
                     +---------+----------+
                               |
                     +---------v----------+
                     | engine._cross_span |  PS019-PS023
                     +---------+----------+
                               |
                     +---------v----------+
                     | report.render_*    |  text | JSON | SARIF 2.1.0
                     +--------------------+
```

| Module | Responsibility |
| --- | --- |
| `version.py` | Version string, Baysöz Labs attribution, project URLs. |
| `codes.py` | Stable rule catalog (`PS001`–`PS024`) with severities and help URIs. |
| `threshold.py` | Exact probability ↔ 56-bit threshold conversion, adjusted counts, `R >= T`. |
| `tracestate.py` | W3C tracestate parsing, `ot` sub-list validation, `th`/`rv` decoding. |
| `traceid.py` | TraceID/span ID validation, W3C sampled/random flag helpers. |
| `model.py` | Span normalisation, flag handling, per-span analysis. |
| `engine.py` | Orchestration, trace grouping, cross-span invariants, result model. |
| `report.py` | Deterministic text, JSON and SARIF renderers. |
| `cli.py` | `scan`, `decode`, `threshold`, `--version`, `--help`. |

## 3. Input contract

The scanner accepts either a top-level array of span records or an object with a
`spans`, `records` or `checkpoints` array. Optional top-level keys: `name`,
`description`, `mode` (`trace` or `pipeline`).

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

* `flags` may be an integer, a numeric string, a mapping
  `{"sampled": true, "random": true}`, or the top-level booleans `sampled` and
  `random`.
* `tracestate` may be a full W3C header (`vendor=abc,ot=...`) or a bare
  `ot` sub-list (`th:c;rv:...`).
* `sequence` orders checkpoints when `mode` is `pipeline`.

## 4. Decision model

For every span the engine reconstructs the randomness source in priority order:

1. explicit `rv` in the tracestate (preferred);
2. the low 56 bits of the TraceID when the W3C random flag is set;
3. the low 56 bits of the TraceID as a *presumption* when the flag is unset
   (emits `PS018`);
4. no usable randomness (any threshold becomes unverifiable, `PS017`).

The expected decision is then `R >= T`. A mismatch with the sampled flag is
`PS016`.

## 5. Cross-span invariants

Records are grouped by TraceID. The following invariants are always enforced:

* `PS020` — explicit `rv` must not change inside a trace.
* `PS019` — the W3C random-trace-id flag must not flip inside a trace.

In `pipeline` mode (downstream sampler checkpoints for the same span lineage),
records are ordered by `sequence` and the engine additionally enforces:

* `PS021` — downstream thresholds must not decrease (probability must not rise).
* `PS022` — a downstream stage cannot sample a span that an earlier stage
  dropped.
* `PS020` — explicit randomness must not be erased downstream.
* `PS023` — stages must be ordered monotonically.

## 6. Determinism

* All sampling arithmetic uses integers; probability conversion uses
  `fractions.Fraction` with round-half-up, never binary floating point for the
  threshold itself.
* Findings are sorted by `(span_index, severity desc, rule, message)`.
* Reports contain no timestamps, hostnames, random IDs or process state.
* `json.dumps` is called with stable key order and `ensure_ascii=False`.

This makes byte-identical output across runs, machines and Python patch
releases a testable property.

## 7. Output formats

* **Text** — human review, includes attribution and a `PASS`/`FAIL` summary.
* **JSON** — machine consumption, includes `tool`, `version`, `attribution`,
  `summary`, `findings` and a `verdict` block.
* **SARIF 2.1.0** — GitHub code scanning and CI annotation. Each result maps a
  rule to a physical location in the input document and carries trace/span
  logical locations.

## 8. Exit codes

| Code | Meaning |
| --- | --- |
| `0` | No finding at or above `--fail-on`. |
| `1` | Findings at or above `--fail-on`. |
| `2` | Usage error, unreadable input or invalid document. |

## 9. Security posture

* No `eval`, `exec`, `pickle`, `yaml.load` or dynamic import of input.
* No subprocess execution and no shell invocation.
* No filesystem writes by the scanner; output is stdout only.
* JSON input is parsed with the standard library parser; malformed input is
  rejected with exit code `2`.
* The rule catalog is static and shipped in-package.

## 10. Extension points

* Add a rule to `codes.py` and emit a `Violation` from `model.py` or `engine.py`.
* Add a renderer to `report.py`; the `AnalysisResult` model is renderer-neutral.
* Add a new document shape in `model.load_document` without touching the engine.

---

Baysöz Labs <baysozlabs@proton.me>
