"""Run the deterministic checks and assemble the report."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

from rubricguard import __version__
from rubricguard.advisory import AdvisoryAnalyzer, run_advisors
from rubricguard.bundle import AuditBundle
from rubricguard.catalog import RULES
from rubricguard.context import AuditContext
from rubricguard.findings import AuditReport, Finding, FindingSource, Severity, verdict_for
from rubricguard.junit import TestResults
from rubricguard.rules import (
    alignment,
    ambiguity,
    contradiction,
    risk,
    structure,
    verifiability,
)
from rubricguard.verifiability import profile_criteria

Check = Callable[[AuditContext], Iterable[Finding]]

CHECKS: tuple[Check, ...] = (
    structure.check,
    alignment.check,
    ambiguity.check,
    contradiction.check,
    verifiability.check,
    risk.check,
)


def run_checks(ctx: AuditContext, checks: Sequence[Check] = CHECKS) -> list[Finding]:
    findings: list[Finding] = []
    for check in checks:
        for finding in check(ctx):
            if finding.rule_id not in RULES:
                raise RuntimeError(f"check emitted unregistered rule id {finding.rule_id}")
            if finding.source is not FindingSource.DETERMINISTIC:
                raise RuntimeError("deterministic checks must emit deterministic findings")
            findings.append(finding)
    # Two checks can legitimately reach the same conclusion; report it once.
    unique = {f.fingerprint: f for f in findings}
    return sorted(unique.values(), key=Finding.sort_key)


def audit(
    bundle: AuditBundle,
    test_results: TestResults | None = None,
    *,
    checks: Sequence[Check] = CHECKS,
    advisors: Sequence[AdvisoryAnalyzer] = (),
) -> AuditReport:
    ctx = AuditContext(bundle=bundle, test_results=test_results)
    findings = run_checks(ctx, checks)
    counts = {s: sum(1 for f in findings if f.severity is s) for s in Severity}
    verdict = verdict_for(findings)  # fixed before any advisory analyser runs
    advisory, advisory_errors = run_advisors(advisors, bundle, findings)
    return AuditReport(
        tool_version=__version__,
        task_id=bundle.task.id,
        rubric_id=bundle.rubric.id,
        verdict=verdict,
        counts=counts,
        findings=findings,
        coverage=ctx.coverage,
        criteria=profile_criteria(ctx.criteria, ctx.bundle.tests),
        advisory_findings=advisory,
        advisory_errors=advisory_errors,
    )
