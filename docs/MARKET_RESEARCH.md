# Market Research — OpenTelemetry Consistent Probability Sampling Conformance

**Owner:** Baysöz Labs <baysozlabs@proton.me>
**Date:** 2026-12-10
**Division:** Systems Observability
**Project:** `baysoz-samplerproof`

## 1. Executive summary

Distributed tracing only produces trustworthy data when every participant makes
the *same* sampling decision for a trace. OpenTelemetry is standardising this as
**Consistent Probability Sampling**: a 56-bit rejection threshold (`T`) is
carried in the tracestate `ot` entry as `th`, a 56-bit randomness value (`R`) is
carried as `rv` (or derived from the TraceID), and every sampler keeps a span
when `R >= T`.

The specification is currently **[Development]** and the cross-implementation
audit that precedes stabilisation is exposing real, shipping inconsistencies.
There is **no offline, deterministic, CI-friendly tool** that validates the
`ot` encoding, the decision algebra, or the invariants a span acquires as it
moves through parent/child and downstream sampler stages. `baysoz-samplerproof`
fills that gap.

## 2. How the opportunity was mined

The selection process combined the 100-repository Baysöz Labs catalogue with
live GitHub search on 2026-12-10.

```text
$ gh search repos "observability language:go stars:>2000" --limit 15
25988 cilium/cilium        eBPF-based Networking, Security, and Observability
23153 vectordotdev/vector  A high-performance observability data pipeline
 7860 open-telemetry/opentelemetry-collector
 5090 open-telemetry/opentelemetry-collector-contrib
 4415 open-telemetry/opentelemetry-specification
 4337 deepflowio/deepflow  eBPF Observability - Distributed Tracing and Profiling
 5278 cilium/tetragon      eBPF-based Security Observability and Runtime Enforcement
```

```text
$ gh search repos "opentelemetry" --limit 10 --json fullName,stargazersCount
open-telemetry/opentelemetry-collector           7860
open-telemetry/opentelemetry-go                  6632
open-telemetry/opentelemetry-specification       4415
open-telemetry/opentelemetry-dotnet              3772
open-telemetry/opentelemetry-js                  3551
open-telemetry/opentelemetry-demo                3494
open-telemetry/opentelemetry-python              2739
open-telemetry/opentelemetry-java                2491
```

Live issue search surfaced the active stabilisation work in
`open-telemetry/opentelemetry-specification`:

| Issue | Title | State |
| --- | --- | --- |
| #5438 | `[sampling] Stabilize Consistent Probability Sampling` | open (2026-11-19) |
| #5439 | `Stabilize Sampling Requirements and IdGenerator randomness` | open (2026-11-25) |
| #5440 | `Stabilize ProbabilitySampler and consistent probability sampling spec` | open (2026-11-20) |
| #5450 | `Clarify ParentBased threshold consistency and erasure requirements in tracestate-probability-sampling.md` | open (2026-12-08) |
| #5318 | `Clarify exemplar sampling for cardinality-overflow measurements` | open (2026-11-23) |

Issue #5450 is the strongest signal. It documents that **zero** SDK
implementations of `ParentBased` validate the threshold or erase an inconsistent
`th`, and that the newer `ComposableParentThreshold` implementations disagree:

* PHP and Python check consistency in both directions (`sampled == (R >= T)`).
* Java checks consistency only for sampled parents.
* C++, Kotlin, JavaScript and the SDK specification do not specify the check.

That is exactly the class of defect an offline conformance oracle can catch
before a fleet ships divergent traces.

## 3. Why this is not redundant with the existing catalogue

The Baysöz Labs catalogue already contains several tracing/observability tools.
None of them own this problem:

| Existing project | Owns | Does **not** cover |
| --- | --- | --- |
| `baysoz-tracecontinuity` | W3C trace-context continuity, `traceparent` propagation | `ot` sampling sub-keys, `R >= T`, adjusted counts |
| `baysoz-tailcanon` | Tail-sampling *policy* conformance | Head/consistent probability algebra, `th`/`rv` encoding |
| `baysoz-semconvproof` | Span semantic-convention attributes | Sampling thresholds and randomness |
| `baysoz-metriccanon` | Metric semantic conventions | Trace-to-metric adjusted-count integrity |
| `baysoz-nathist` | Prometheus native-histogram geometry | Trace sampling decisions |
| `baysoz-cardinalis` | Cardinality risk | Per-span probability consistency |

The new tool is deliberately complementary: it consumes the same OTLP-shaped
span records but reasons about **sampling probability integrity**, a distinct
failure domain with its own specification, arithmetic and adversarial surface.

## 4. The concrete pain points

### 4.1 Incomplete traces after a sampler change

The specification explicitly warns that old `TraceIdRatioBased` implementations
were underspecified and that SDKs may disagree for the same input. Mixed-version
fleets therefore produce traces with holes. Operators need a way to prove that
every hop agrees on `R`, `T` and the sampled bit *before* rolling out a new
sampler.

### 4.2 Unreliable span-to-metrics and adjusted counts

The adjusted count (`1 / probability`) is the basis for deriving metrics from
sampled spans. A single downstream stage that lowers the threshold — or erases
`rv` and re-derives randomness from a different source — silently corrupts every
metric built on top of it. This is not visible in a dashboard and rarely caught
by unit tests.

### 4.3 Collector and gateway drifts

Collectors, gateways and vendor agents all read and rewrite tracestate. A
misconfigured processor that strips `rv`, regenerates `th`, or flips the W3C
random flag creates a statistical error that compounds across the pipeline.
There is no linter that treats a sampling pipeline as a **linear contract** and
checks monotonic threshold behaviour.

### 4.4 Reviewer fatigue and manual audits

The spec's own maintainers are performing a manual cross-implementation audit
(#5440, #5450). A deterministic oracle turns that audit into a repeatable CI
step with machine-readable SARIF output.

### 4.5 Migration to W3C Trace Context Level 2 randomness

W3C Trace Context Level 2 adds a **random-trace-id** flag (bit 1 of trace
flags). Using the TraceID's low 56 bits as `R` without that flag is a
migration-period presumption. Tools must surface it as a warning rather than
silently accepting it.

## 5. Target users

* Platform and SRE teams running OpenTelemetry Collectors, gateways and agents.
* Observability vendors and SDK maintainers validating cross-language parity.
* Security and supply-chain reviewers who want a deterministic, offline gate in
  CI.
* Teams migrating from legacy `TraceIdRatioBased` to consistent probability
  sampling.

## 6. Why this stack

* **Python 3.13 + `uv`** — the oracle is CPU-light, deterministic and must run
  anywhere with zero services. Exact integer arithmetic and `Fraction` give
  reproducible 56-bit thresholds without native dependencies.
* **Zero runtime dependencies** — no parsers, no network, no local LLMs, no
  telemetry. The tool is safe to run on untrusted span exports.
* **SARIF 2.1.0** — first-class integration with GitHub code scanning and any
  CI that consumes SARIF.

## 7. Success criteria

1. Every published `th`/`rv` value is validated against the specification's
   hex, length, canonicalisation and trailing-zero rules.
2. Every sampled bit is checked against `R >= T` when randomness is available.
3. Cross-span invariants (stable `rv`, stable random flag, monotonic downstream
   threshold, no revived dropped spans) are enforced in pipeline mode.
4. Findings are emitted deterministically as text, JSON and SARIF.
5. The tool is adopted as a pre-merge gate for sampler and collector changes.

## 8. References

* OpenTelemetry, `specification/trace/tracestate-probability-sampling.md`
  (Status: Development).
* OpenTelemetry, `specification/trace/tracestate-handling.md` (`th` and `rv`
  encoding).
* OpenTelemetry, `specification/trace/sdk.md` (ProbabilitySampler, TraceID
  randomness, explicit randomness).
* W3C Trace Context Level 2, sampled flag (bit 0) and random-trace-id flag
  (bit 1).
* OpenTelemetry specification issues #5438, #5439, #5440, #5450, #5318.

---

Baysöz Labs <baysozlabs@proton.me> · https://github.com/yazilimbaysoz-svg
