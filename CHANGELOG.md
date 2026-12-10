# Changelog

All notable changes to `baysoz-samplerproof` are documented here. The format is
based on Keep a Changelog and the project follows Semantic Versioning.

**Owner:** Baysöz Labs <baysozlabs@proton.me>

## [1.0.0] — 2026-12-10

### Added

* Offline conformance oracle for OpenTelemetry consistent probability sampling.
* Exact 56-bit rejection-threshold arithmetic (probability ↔ `th`, adjusted
  count, `R >= T` decision) with `fractions.Fraction` and integer rounding.
* W3C tracestate parser with `ot` sub-list validation, `th` canonicalisation and
  strict `rv` encoding checks.
* TraceID low-56-bit randomness derivation and W3C sampled (bit 0) and
  random-trace-id (bit 1) flag handling.
* Twenty-four deterministic rules (`PS001`–`PS024`) covering encoding, identity,
  decision and lineage conformance.
* Cross-span invariants: stable `rv`, stable random flag, and pipeline mode with
  monotonic threshold, no revived drops and no erased randomness.
* Deterministic text, JSON and SARIF 2.1.0 renderers with Baysöz Labs
  attribution.
* CLI: `scan`, `decode`, `threshold`, `--version`, `--help`, with
  `--fail-on error|warning|none` and `--format text|json|sarif`.
* Public Python API: `analyze_text`, `analyze_file`, `analyze_records`,
  `parse_tracestate`, `probability_to_threshold`, `format_threshold` and more.
* Enterprise documentation: market research, architecture, rule catalog, plan,
  security policy and CI workflow.
* 83 tests, Ruff `E,F,W,S,B` clean, Semgrep `p/default` clean.
* MIT license and explicit Baysöz Labs <baysozlabs@proton.me> attribution on
  every public surface, including `--version`, `--help`, JSON and SARIF output.

### Security

* Zero runtime dependencies, no network, no subprocess, no dynamic execution.
* Strict input validation and escaped machine-readable output.

---

Baysöz Labs <baysozlabs@proton.me>
