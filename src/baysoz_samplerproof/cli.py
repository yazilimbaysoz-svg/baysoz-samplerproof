"""Command-line interface for baysoz-samplerproof.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from typing import Sequence

from .engine import analyze_text
from .model import DocumentError
from .report import render_json, render_sarif, render_text, summary_line
from .threshold import (
    ThresholdError,
    describe_threshold,
    format_threshold,
    probability_to_threshold,
    threshold_to_probability,
)
from .tracestate import parse_tracestate
from .version import ATTRIBUTION, HOMEPAGE, PROJECT, __version__, version_string

_DESCRIPTION = (
    "Offline conformance and adversarial tampering oracle for OpenTelemetry "
    "consistent probability sampling (tracestate ot/th/rv)."
)
_EPILOG = f"{PROJECT} {__version__} — {ATTRIBUTION}\n{HOMEPAGE}"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROJECT,
        description=_DESCRIPTION,
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=version_string(),
        help="show version and attribution",
    )
    subparsers = parser.add_subparsers(dest="command")

    scan = subparsers.add_parser(
        "scan",
        help="analyze a JSON span document",
        description="Analyze a JSON span document for probability-sampling conformance.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    scan.add_argument("path", nargs="?", default="-", help="input JSON file or - for stdin")
    scan.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help="output format (default: text)",
    )
    scan.add_argument(
        "--fail-on",
        choices=("error", "warning", "none"),
        default="error",
        help="lowest severity that produces a non-zero exit (default: error)",
    )

    decode = subparsers.add_parser(
        "decode",
        help="decode a tracestate ot value or header",
        description="Decode and validate a tracestate header or bare ot value.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    decode.add_argument("value", help="tracestate header or ot sub-list")
    decode.add_argument("--format", choices=("text", "json"), default="text")

    threshold = subparsers.add_parser(
        "threshold",
        help="convert a sampling probability to a canonical th value",
        description="Compute the exact 56-bit rejection threshold for a probability.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    group = threshold.add_mutually_exclusive_group(required=True)
    group.add_argument("--probability", help="sampling probability in (0, 1]")
    group.add_argument("--one-in", type=int, help="sampling ratio, e.g. 100 for 1-in-100")
    threshold.add_argument("--format", choices=("text", "json"), default="text")

    return parser


def _read_input(path: str) -> tuple[str, str]:
    if path == "-":
        return sys.stdin.read(), "<stdin>"
    with open(path, encoding="utf-8") as handle:
        return handle.read(), path


def _cmd_scan(args: argparse.Namespace) -> int:
    try:
        text, source = _read_input(args.path)
    except OSError as exc:
        print(f"{PROJECT}: cannot read {args.path}: {exc}", file=sys.stderr)
        return 2
    try:
        result = analyze_text(text, source=source)
    except DocumentError as exc:
        print(f"{PROJECT}: {exc}", file=sys.stderr)
        return 2
    if args.format == "json":
        sys.stdout.write(render_json(result, fail_on=args.fail_on))
    elif args.format == "sarif":
        sys.stdout.write(render_sarif(result))
    else:
        print(render_text(result, fail_on=args.fail_on))
    _, passed = summary_line(result, fail_on=args.fail_on)
    return 0 if passed else 1


def _cmd_decode(args: argparse.Namespace) -> int:
    parsed = parse_tracestate(args.value)
    payload = {
        "tool": PROJECT,
        "version": __version__,
        "attribution": ATTRIBUTION,
        "tracestate": args.value,
        "ot_value": parsed.ot_value,
        "members": parsed.members,
        "threshold": (
            describe_threshold(parsed.threshold) if parsed.threshold is not None else None
        ),
        "randomness": (
            {"value": parsed.randomness, "hex": f"{parsed.randomness:014x}"}
            if parsed.randomness is not None
            else None
        ),
        "violations": [
            {
                "rule": violation.code,
                "severity": violation.severity,
                "message": violation.message,
                "detail": violation.detail,
            }
            for violation in parsed.violations
        ],
    }
    if args.format == "json":
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"{PROJECT} {__version__} — {ATTRIBUTION}")
        print(f"tracestate: {args.value}")
        print(f"ot value:   {parsed.ot_value if parsed.ot_value is not None else '-'}")
        if parsed.threshold is not None:
            info = describe_threshold(parsed.threshold)
            print(
                "threshold:  th:{hex}  probability={prob}  adjusted_count={adj}".format(
                    hex=info["threshold_hex"],
                    prob=info["probability"],
                    adj=info["adjusted_count"],
                )
            )
        else:
            print("threshold:  -")
        if parsed.randomness is not None:
            print(f"randomness: rv:{parsed.randomness:014x}  value={parsed.randomness}")
        else:
            print("randomness: -")
        if parsed.violations:
            for violation in parsed.violations:
                print(
                    f"{violation.severity.upper():7} {violation.code} {violation.message}"
                )
        else:
            print("violations: none")
    return 1 if any(v.severity == "error" for v in parsed.violations) else 0


def _cmd_threshold(args: argparse.Namespace) -> int:
    try:
        if args.probability is not None:
            probability = Fraction(str(args.probability))
            if not 0 < probability <= 1:
                raise ThresholdError("probability must be in (0, 1]")
            value = probability_to_threshold(probability)
            label = {"probability": str(args.probability)}
        else:
            if args.one_in < 1:
                raise ThresholdError("--one-in must be positive")
            value = probability_to_threshold(Fraction(1, args.one_in))
            label = {"one_in": args.one_in}
    except (ThresholdError, ValueError, ZeroDivisionError) as exc:
        print(f"{PROJECT}: {exc}", file=sys.stderr)
        return 2

    info = describe_threshold(value)
    payload = {
        "tool": PROJECT,
        "version": __version__,
        "attribution": ATTRIBUTION,
        "input": label,
        "threshold_hex": format_threshold(value),
        "threshold_decimal": value,
        "probability": round(threshold_to_probability(value), 9),
        "adjusted_count": round(info["adjusted_count"] or 0.0, 9),
    }
    if args.format == "json":
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"{PROJECT} {__version__} — {ATTRIBUTION}")
        print(f"input:      {label}")
        print(f"threshold:  th:{payload['threshold_hex']}  ({value})")
        print(f"probability: {payload['probability']}")
        print(f"adjusted:   {payload['adjusted_count']}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return _cmd_scan(args)
    if args.command == "decode":
        return _cmd_decode(args)
    if args.command == "threshold":
        return _cmd_threshold(args)
    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
