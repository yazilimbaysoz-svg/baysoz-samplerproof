"""Deterministic rule catalog for baysoz-samplerproof.

Each rule has a stable identifier, a default severity and a human-readable
description. The catalog is the single source of truth shared by the text,
JSON and SARIF renderers.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

from dataclasses import dataclass

ERROR = "error"
WARNING = "warning"
INFO = "info"

SEVERITY_ORDER = {INFO: 0, WARNING: 1, ERROR: 2}

_HELP_BASE = (
    "https://github.com/yazilimbaysoz-svg/baysoz-samplerproof/"
    "blob/main/docs/RULES.md"
)


@dataclass(frozen=True)
class Rule:
    code: str
    title: str
    severity: str
    description: str

    @property
    def help_uri(self) -> str:
        return f"{_HELP_BASE}#{self.code.lower()}"


RULES: dict[str, Rule] = {
    rule.code: rule
    for rule in (
        Rule(
            "PS001",
            "invalid-tracestate-entry",
            ERROR,
            "A tracestate list member is not a valid key=value pair.",
        ),
        Rule(
            "PS002",
            "duplicate-ot-entry",
            ERROR,
            "The tracestate header contains more than one ot entry.",
        ),
        Rule(
            "PS003",
            "ot-entry-too-long",
            ERROR,
            "The ot tracestate value exceeds the 256-character W3C limit.",
        ),
        Rule(
            "PS004",
            "invalid-ot-member",
            ERROR,
            "An ot sub-list member is not a key:value pair.",
        ),
        Rule(
            "PS005",
            "invalid-subkey",
            ERROR,
            "An ot sub-key does not match the lowercase ABNF.",
        ),
        Rule(
            "PS006",
            "invalid-subvalue",
            ERROR,
            "An ot sub-value contains characters outside the allowed set.",
        ),
        Rule(
            "PS007",
            "duplicate-subkey",
            ERROR,
            "The same ot sub-key appears more than once.",
        ),
        Rule(
            "PS008",
            "unknown-subkey",
            WARNING,
            "An ot sub-key is not defined by the OpenTelemetry specification.",
        ),
        Rule(
            "PS009",
            "invalid-th-format",
            ERROR,
            "The th value is not 1-14 lowercase hexadecimal digits.",
        ),
        Rule(
            "PS010",
            "noncanonical-th",
            WARNING,
            "The th value carries trailing hex zeros and is not canonical.",
        ),
        Rule(
            "PS011",
            "invalid-rv-format",
            ERROR,
            "The rv value is not exactly 14 lowercase hexadecimal digits.",
        ),
        Rule(
            "PS012",
            "invalid-traceid",
            ERROR,
            "The trace id is not 32 lowercase hexadecimal characters.",
        ),
        Rule(
            "PS013",
            "invalid-spanid",
            WARNING,
            "The span id is not 16 lowercase hexadecimal characters.",
        ),
        Rule(
            "PS014",
            "sampled-without-th",
            INFO,
            "A sampled span has no th value, so its probability is unknown.",
        ),
        Rule(
            "PS015",
            "unsampled-with-th",
            WARNING,
            "An unsampled span carries a threshold; encodings are defined for sampled spans.",
        ),
        Rule(
            "PS016",
            "decision-inconsistent",
            ERROR,
            "The sampled flag disagrees with the R >= T decision.",
        ),
        Rule(
            "PS017",
            "unverifiable-decision",
            WARNING,
            "No usable randomness source is available to verify the decision.",
        ),
        Rule(
            "PS018",
            "traceid-randomness-presumed",
            WARNING,
            "TraceID randomness is assumed although the random flag is unset.",
        ),
        Rule(
            "PS019",
            "random-flag-flip",
            ERROR,
            "The W3C random-trace-id flag flips across spans of one trace.",
        ),
        Rule(
            "PS020",
            "rv-mutated",
            ERROR,
            "The explicit randomness value changes inside a single trace.",
        ),
        Rule(
            "PS021",
            "threshold-regression",
            ERROR,
            "A downstream stage lowers the threshold, raising the probability.",
        ),
        Rule(
            "PS022",
            "dropped-span-revived",
            ERROR,
            "A downstream stage samples a span that an earlier stage dropped.",
        ),
        Rule(
            "PS023",
            "stage-order-invalid",
            WARNING,
            "Explicit sampling stages are not ordered monotonically.",
        ),
        Rule(
            "PS024",
            "invalid-flags",
            WARNING,
            "The span flags field could not be interpreted as trace flags.",
        ),
    )
}


@dataclass(frozen=True)
class Violation:
    """A single rule violation emitted by the analysis engine."""

    code: str
    message: str
    detail: str = ""

    @property
    def severity(self) -> str:
        return RULES[self.code].severity

    @property
    def title(self) -> str:
        return RULES[self.code].title


def get_rule(code: str) -> Rule:
    """Return the rule with ``code`` or raise ``KeyError``."""
    return RULES[code]
