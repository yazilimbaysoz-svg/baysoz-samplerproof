# Security Policy — baysoz-samplerproof

**Owner:** Baysöz Labs <baysozlabs@proton.me>

## Supported versions

| Version | Supported |
| --- | --- |
| 1.x | yes |

## Reporting a vulnerability

Email **baysozlabs@proton.me** with:

* a description of the issue,
* the affected version and command line,
* a minimal reproducer or input document,
* the impact you believe is possible.

Please do not open a public issue for an unpatched vulnerability. Baysöz Labs
aims to acknowledge reports within 5 business days and to publish a coordination
timeline after triage.

## Threat model

`baysoz-samplerproof` parses untrusted JSON span exports. The relevant threats
are:

1. **Malicious input** — deeply nested JSON, very large arrays, non-UTF-8 or
   malformed documents.
2. **Resource exhaustion** — oversized tracestate strings or span counts causing
   quadratic behaviour or unbounded memory.
3. **Code execution** — input being interpreted as code or templates.
4. **Output injection** — untrusted span names or trace IDs forging report
   lines or SARIF fields.
5. **Supply chain** — a compromised dependency or build step.

## Controls

* Input is parsed with the Python standard library `json` parser only.
* No `eval`, `exec`, `compile`, `pickle`, `yaml.load`, `subprocess`, shell or
  dynamic import of input.
* No network I/O at runtime and no telemetry.
* No local LLMs and no external services.
* All analysis is linear in the number of spans except trace grouping and
  sorting, which are `O(n log n)`.
* Trace IDs, span IDs and sub-values are validated against strict regular
  expressions before being used.
* The SARIF/JSON renderers use `json.dumps`, which escapes all untrusted
  strings.
* Findings are attached to fixed rule identifiers; the rule catalog is shipped
  in-package and cannot be overridden by input.
* The scanner is read-only: it writes only to stdout/stderr.

## Recommended CI usage

```bash
uv run baysoz-samplerproof scan telemetry-snapshot.json --format sarif > samplerproof.sarif
```

Run the scanner in an unprivileged job with `permissions: contents: read`.
Treat exit codes `1` and `2` as gate failures.

## Dependency policy

The runtime dependency set is intentionally empty. Development dependencies are
limited to `pytest`, `ruff` and `semgrep` and are installed in an isolated `uv`
environment. The package build uses `setuptools` only.

## Disclosure

Once a fix is available, Baysöz Labs will publish a `CHANGELOG.md` entry and a
GitHub security advisory. Credit is given to reporters who request it.

---

Baysöz Labs <baysozlabs@proton.me>
