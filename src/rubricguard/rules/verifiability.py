"""Verifiability: can each criterion actually be decided, and is the evidence there?"""

from __future__ import annotations

from rubricguard import catalog
from rubricguard.bundle import Criterion, CriterionKind, VerificationMethod
from rubricguard.context import AuditContext, fmt_points
from rubricguard.findings import Confidence, Finding, Severity
from rubricguard.junit import TestStatus
from rubricguard.rules.ambiguity import HEAVY_SHARE
from rubricguard.verifiability import Verifiability, classify, missing_tests

JUDGMENT_SHARE_LIMIT = 0.5
HIGH = Confidence.HIGH


def check(ctx: AuditContext) -> list[Finding]:
    return [*_test_links(ctx), *_judgment(ctx), *_reference_evidence(ctx)]


def _test_links(ctx: AuditContext) -> list[Finding]:
    tests = ctx.bundle.tests
    out = []
    for c in ctx.criteria:
        where = [f"criterion:{c.id}"]
        method = c.verification.method
        if method is not VerificationMethod.MANUAL and not c.verification.tests:
            out.append(
                catalog.VER_NO_TESTS.finding(
                    severity=Severity.ERROR,
                    confidence=HIGH,
                    locations=where,
                    message=f"{c.id} is verified '{method}' but lists no tests.",
                    evidence=[f"method: {method}"],
                )
            )
        if method is VerificationMethod.MANUAL and c.verification.tests:
            out.append(
                catalog.VER_METHOD_MISMATCH.finding(
                    severity=Severity.INFO,
                    confidence=HIGH,
                    locations=where,
                    message=f"{c.id} lists tests but its method is manual.",
                    evidence=c.verification.tests,
                )
            )
        for test_id in missing_tests(c, tests):
            out.append(
                catalog.VER_UNKNOWN_TEST.finding(
                    severity=Severity.ERROR,
                    confidence=HIGH,
                    locations=where,
                    message=f"{c.id} relies on test {test_id!r}, which is not in the inventory.",
                    evidence=[test_id],
                )
            )
    referenced = [c for c in ctx.criteria if c.verification.tests]
    if tests is None and referenced:
        out.append(
            catalog.VER_NO_INVENTORY.finding(
                severity=Severity.INFO,
                confidence=HIGH,
                locations=[f"criterion:{c.id}" for c in referenced],
                message=f"{len(referenced)} criteria name tests, but there is no test inventory.",
            )
        )
    if tests is not None:
        used = {t for c in ctx.criteria for t in c.verification.tests}
        out += [
            catalog.VER_UNUSED_TEST.finding(
                severity=Severity.INFO,
                confidence=HIGH,
                locations=[f"test:{t.id}"],
                message=f"Test {t.id} is not referenced by any criterion.",
                evidence=[t.id],
            )
            for t in tests.inventory
            if t.id not in used
        ]
    return out


def _is_heavy(ctx: AuditContext, c: Criterion) -> bool:
    return c.gating or c.points >= HEAVY_SHARE * ctx.bundle.rubric.total_points


def _judgment(ctx: AuditContext) -> list[Finding]:
    tests = ctx.bundle.tests
    judged = [c for c in ctx.criteria if classify(c, tests) is Verifiability.JUDGMENT]
    out = [
        catalog.VER_HEAVY_JUDGMENT.finding(
            severity=Severity.WARNING,
            confidence=Confidence.MEDIUM,
            locations=[f"criterion:{c.id}"],
            message=f"{c.id} ({fmt_points(c.points)} pts{', gating' if c.gating else ''}) has "
            "no test and no concrete condition.",
            evidence=[c.text],
        )
        for c in judged
        if c.kind is not CriterionKind.PENALTY and _is_heavy(ctx, c)
    ]
    scored = [c for c in judged if c.kind is not CriterionKind.PENALTY]
    judged_points = sum(c.points for c in scored)
    total = ctx.bundle.rubric.total_points
    if judged_points > JUDGMENT_SHARE_LIMIT * total:
        out.append(
            catalog.VER_JUDGMENT_SHARE.finding(
                severity=Severity.WARNING,
                confidence=Confidence.MEDIUM,
                locations=["rubric"],
                message=f"{fmt_points(judged_points)} of {fmt_points(total)} points come from "
                "criteria that only a grader's judgement can decide.",
                evidence=[
                    f"judgment_points={fmt_points(judged_points)}",
                    f"total_points={fmt_points(total)}",
                ],
            )
        )
    return out


def _reference_evidence(ctx: AuditContext) -> list[Finding]:
    results = ctx.test_results
    if results is None:
        return []
    out = []
    for c in ctx.criteria:
        for test_id in c.verification.tests:
            status = results.lookup(test_id)
            where = [f"criterion:{c.id}", f"test:{test_id}"]
            if status is None:
                out.append(
                    catalog.VER_NOT_IN_RESULTS.finding(
                        severity=Severity.WARNING,
                        confidence=HIGH,
                        locations=where,
                        message=f"The reference run has no (unambiguous) result for {test_id!r}, "
                        f"which {c.id} depends on.",
                        evidence=[test_id],
                    )
                )
            elif status is TestStatus.SKIPPED:
                out.append(
                    catalog.VER_SKIPPED.finding(
                        severity=Severity.WARNING,
                        confidence=HIGH,
                        locations=where,
                        message=f"{test_id!r} was skipped in the reference run; "
                        f"{c.id} depends on it.",
                        evidence=[test_id, "skipped"],
                    )
                )
    return out
