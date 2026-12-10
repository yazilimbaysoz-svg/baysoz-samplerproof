# PLAN — baysoz-samplerproof

**Owner:** Baysöz Labs <baysozlabs@proton.me>
**Status:** v1.0.0 shipped

## Mission

Provide the reference offline conformance gate for OpenTelemetry consistent
probability sampling so that mixed-version fleets cannot ship inconsistent
`th`/`rv`/sampled decisions, corrupted adjusted counts, or non-monotonic
downstream samplers.

## Phases

### Phase 0 — Research (complete)

* Mined the 100-repository Baysöz Labs catalogue for overlaps.
* Mined live GitHub trends and specification issues (#5438, #5439, #5440,
  #5450, #5318).
* Confirmed no existing project validates `ot` threshold/randomness algebra.

### Phase 1 — Core arithmetic (complete)

* Exact `Fraction`-based probability → 56-bit threshold conversion.
* Canonical `th` encoding with trailing-zero normalisation.
* Adjusted-count and probability reconstruction.
* `R >= T` decision function with inclusive boundary tests.

### Phase 2 — Parsing and validation (complete)

* W3C tracestate header and bare `ot` sub-list parsing.
* Key/value ABNF, uniqueness, length and canonicalisation checks.
* `rv` format checks and TraceID low-56-bit derivation.
* W3C sampled (bit 0) and random-trace-id (bit 1) flag handling.

### Phase 3 — Analysis engine (complete)

* Per-span decision verification and migration warnings.
* Cross-span invariants: stable `rv`, stable random flag.
* Pipeline mode: monotonic thresholds, no revived drops, no erased randomness,
  stage ordering.

### Phase 4 — Reporting and CI (complete)

* Deterministic text, JSON and SARIF 2.1.0 output.
* `--fail-on error|warning|none` release thresholds.
* `scan`, `decode`, `threshold`, `--version`, `--help` commands.
* GitHub Actions quality gates and package-attribution verification.

### Phase 5 — Release (complete)

* 83 unit/integration tests, Ruff (`E,F,W,S,B`) clean, Semgrep `p/default`
  clean.
* Adversarial tribunal run against clean and tampered fixtures.
* Published to GitHub with MIT license and Baysöz Labs attribution.

## Future work (non-blocking)

* Add OTLP protobuf/JSON span exporters as additional input adapters.
* Add a `--baseline` mode to diff two pipeline snapshots.
* Publish a pre-commit hook and a reusable GitHub Action wrapper.
* Track specification stabilisation and add a `--spec-version` profile once the
  `th`/`rv` semantics are marked Stable.

## Definition of done

* [x] Enterprise repository layout and documentation.
* [x] Zero runtime dependencies and offline operation.
* [x] Deterministic output and stable rule identifiers.
* [x] `uv`-based install and reproducible CI.
* [x] Zero findings from the mandated static and security gates.
* [x] Unanimous adversarial tribunal pass.

---

Baysöz Labs <baysozlabs@proton.me>
