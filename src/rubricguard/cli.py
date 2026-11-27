"""Command-line interface.

Exit codes for ``audit``: 0 = no finding at or above --fail-on; 1 = findings at or above
--fail-on. For ``review``: 0 = approved; 1 = changes required or review pending.
Both: 2 = the input could not be read or is malformed.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from rubricguard import __version__
from rubricguard.catalog import RULES
from rubricguard.engine import audit
from rubricguard.errors import InputError
from rubricguard.findings import AuditReport, Severity
from rubricguard.loader import load_bundle, load_reviews
from rubricguard.render import render_markdown, render_review
from rubricguard.review import ReviewStatus, apply_reviews
from rubricguard.schemas import export_schemas

EXIT_OK, EXIT_FINDINGS, EXIT_INPUT = 0, 1, 2
_FAIL_ON = {"critical": 0, "error": 1, "warning": 2, "never": -1}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rubricguard", description="Audit AI evaluation rubrics.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    a = sub.add_parser("audit", help="audit a rubric bundle (.yaml, .yml or .json)")
    a.add_argument("bundle", type=Path)
    a.add_argument("--format", choices=["markdown", "json"], default="markdown")
    a.add_argument("-o", "--output", type=Path, help="write the report here instead of stdout")
    a.add_argument(
        "--fail-on",
        choices=list(_FAIL_ON),
        default="error",
        help="lowest severity that makes the exit code 1 (default: error)",
    )

    s = sub.add_parser("schema", help="write JSON Schemas for bundles and reports")
    s.add_argument("--out", type=Path, default=Path("schemas"))

    r = sub.add_parser("review", help="apply human review decisions to a fresh audit")
    r.add_argument("bundle", type=Path)
    r.add_argument("--reviews", type=Path, required=True, help="reviews file (.yaml or .json)")
    r.add_argument("--format", choices=["markdown", "json"], default="markdown")
    r.add_argument("-o", "--output", type=Path)

    sub.add_parser("rules", help="list every rule with its category and title")
    return parser


def _blocking(report: AuditReport, fail_on: str) -> bool:
    limit = _FAIL_ON[fail_on]
    return any(f.severity.rank <= limit for f in report.findings)


def _emit(text: str, output: Path | None) -> None:
    if output is None:
        sys.stdout.write(text)
    else:
        output.write_text(text, encoding="utf-8")


def _input_error(exc: InputError) -> int:
    sys.stderr.write(f"error: cannot read {exc.source}\n")
    for problem in exc.problems:
        sys.stderr.write(f"  - {problem}\n")
    return EXIT_INPUT


def _audit(args: argparse.Namespace) -> int:
    try:
        loaded = load_bundle(args.bundle)
    except InputError as exc:
        return _input_error(exc)
    report = audit(loaded.bundle, loaded.test_results)
    if args.format == "json":
        _emit(report.model_dump_json(indent=2) + "\n", args.output)
    else:
        _emit(render_markdown(report), args.output)
    counts = ", ".join(f"{report.counts[s]} {s}" for s in Severity)
    sys.stderr.write(f"verdict: {report.verdict} ({counts})\n")
    return EXIT_FINDINGS if _blocking(report, args.fail_on) else EXIT_OK


def _review(args: argparse.Namespace) -> int:
    try:
        loaded = load_bundle(args.bundle)
        reviews = load_reviews(args.reviews)
    except InputError as exc:
        return _input_error(exc)
    outcome = apply_reviews(audit(loaded.bundle, loaded.test_results), reviews)
    if args.format == "json":
        _emit(outcome.model_dump_json(indent=2) + "\n", args.output)
    else:
        _emit(render_review(outcome), args.output)
    sys.stderr.write(f"review status: {outcome.status}\n")
    return EXIT_OK if outcome.status is ReviewStatus.APPROVED else EXIT_FINDINGS


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "audit":
        return _audit(args)
    if args.command == "review":
        return _review(args)
    if args.command == "schema":
        for path in export_schemas(args.out):
            sys.stdout.write(f"wrote {path}\n")
        return EXIT_OK
    for rule in RULES.values():
        sys.stdout.write(f"{rule.id}\t{rule.category}\t{rule.title}\n")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
