# Rule Catalog — baysoz-samplerproof

**Owner:** Baysöz Labs <baysozlabs@proton.me>

Every finding uses a stable `PSxxx` identifier. Severities are fixed by the
catalog; use `--fail-on` to choose the release threshold.

## Encoding rules

| Rule | Severity | Title | Meaning |
| --- | --- | --- | --- |
| PS001 | error | invalid-tracestate-entry | A tracestate list member is not `key=value`. |
| PS002 | error | duplicate-ot-entry | More than one `ot` entry in the header. |
| PS003 | error | ot-entry-too-long | The `ot` value exceeds the W3C 256-character limit. |
| PS004 | error | invalid-ot-member | An `ot` member is not `key:value`. |
| PS005 | error | invalid-subkey | Sub-key violates `[a-z][a-z0-9]*`. |
| PS006 | error | invalid-subvalue | Sub-value uses characters outside `[A-Za-z0-9._-]`. |
| PS007 | error | duplicate-subkey | A sub-key appears more than once. |
| PS008 | warning | unknown-subkey | Sub-key is not defined by the specification. |
| PS009 | error | invalid-th-format | `th` is not 1–14 lowercase hex digits. |
| PS010 | warning | noncanonical-th | `th` carries trailing hex zeros. |
| PS011 | error | invalid-rv-format | `rv` is not exactly 14 lowercase hex digits. |

## Identity rules

| Rule | Severity | Title | Meaning |
| --- | --- | --- | --- |
| PS012 | error | invalid-traceid | TraceID is not 32 lowercase hex chars or is all zero. |
| PS013 | warning | invalid-spanid | SpanID is not 16 lowercase hex chars or is all zero. |
| PS024 | warning | invalid-flags | The flags field could not be interpreted. |

## Decision rules

| Rule | Severity | Title | Meaning |
| --- | --- | --- | --- |
| PS014 | info | sampled-without-th | Sampled span has no threshold (probability unknown). |
| PS015 | warning | unsampled-with-th | Unsampled span carries a threshold. |
| PS016 | error | decision-inconsistent | Sampled flag disagrees with `R >= T`. |
| PS017 | warning | unverifiable-decision | Threshold present but no randomness source. |
| PS018 | warning | traceid-randomness-presumed | TraceID randomness used without the random flag. |

## Lineage rules

| Rule | Severity | Title | Meaning |
| --- | --- | --- | --- |
| PS019 | error | random-flag-flip | W3C random-trace-id flag flips inside a trace. |
| PS020 | error | rv-mutated | Explicit randomness changes or is erased downstream. |
| PS021 | error | threshold-regression | Downstream threshold decreases (probability rises). |
| PS022 | error | dropped-span-revived | A downstream stage samples a previously dropped span. |
| PS023 | warning | stage-order-invalid | Explicit `sequence` values are not monotonic. |

## Severity policy

* `error` — statistically incorrect or spec-violating; fail the gate.
* `warning` — suspicious or migration-period risk; review, do not necessarily
  block.
* `info` — informational; probability is unknown but the record may be valid.

---

Baysöz Labs <baysozlabs@proton.me>
