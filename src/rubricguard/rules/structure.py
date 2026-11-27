"""Structural consistency: links resolve, points add up, the threshold is reachable."""

from __future__ import annotations

import math

from rubricguard import catalog
from rubricguard.bundle import CriterionKind
from rubricguard.context import AuditContext, fmt_points
from rubricguard.findings import Confidence, Finding, Severity

HIGH = Confidence.HIGH


def check(ctx: AuditContext) -> list[Finding]:
    return [
        *_dangling_links(ctx),
        *_points(ctx),
        *_zero_weight(ctx),
        *_reference_outcomes(ctx),
    ]


def _dangling_links(ctx: AuditContext) -> list[Finding]:
    known = ctx.requirement_ids
    out = []
    for c in ctx.criteria:
        for req in c.covers:
            if req not in known:
                out.append(
                    catalog.STR_DANGLING_COVERS.finding(
                        severity=Severity.ERROR,
                        confidence=HIGH,
                        message=f"{c.id} covers {req!r}, which the task does not define.",
                        locations=[f"criterion:{c.id}"],
                        evidence=[f"covers: {req}"],
                    )
                )
    if ctx.bundle.tests is not None:
        for t in ctx.bundle.tests.inventory:
            for req in t.covers:
                if req not in known:
                    out.append(
                        catalog.STR_TEST_UNKNOWN_REQUIREMENT.finding(
                            severity=Severity.WARNING,
                            confidence=HIGH,
                            message=f"Test {t.id} covers {req!r}, which the task does not define.",
                            locations=[f"test:{t.id}"],
                            evidence=[f"covers: {req}"],
                        )
                    )
    return out


def _points(ctx: AuditContext) -> list[Finding]:
    rubric = ctx.bundle.rubric
    required = ctx.points(CriterionKind.REQUIRED)
    bonus = ctx.points(CriterionKind.BONUS)
    out = []
    if not math.isclose(required, rubric.total_points, abs_tol=1e-9):
        out.append(
            catalog.STR_POINTS_SUM.finding(
                severity=Severity.ERROR,
                confidence=HIGH,
                message=f"Required criteria sum to {fmt_points(required)} but total_points is "
                f"{fmt_points(rubric.total_points)}.",
                locations=["rubric"],
                evidence=[
                    f"sum(required)={fmt_points(required)}",
                    f"total_points={fmt_points(rubric.total_points)}",
                ],
            )
        )
    achievable = required + bonus
    evidence = [
        f"pass_threshold={fmt_points(rubric.pass_threshold)}",
        f"max_achievable={fmt_points(achievable)}",
    ]
    if rubric.pass_threshold > achievable + 1e-9:
        out.append(
            catalog.STR_UNPASSABLE.finding(
                severity=Severity.CRITICAL,
                confidence=HIGH,
                message=f"pass_threshold is {fmt_points(rubric.pass_threshold)} but a perfect "
                f"submission earns at most {fmt_points(achievable)}.",
                locations=["rubric"],
                evidence=evidence,
            )
        )
    elif rubric.pass_threshold > required + 1e-9:
        out.append(
            catalog.STR_THRESHOLD_NEEDS_BONUS.finding(
                severity=Severity.ERROR,
                confidence=HIGH,
                message=f"pass_threshold {fmt_points(rubric.pass_threshold)} exceeds the "
                f"{fmt_points(required)} points available from required criteria.",
                locations=["rubric"],
                evidence=evidence,
            )
        )
    return out


def _zero_weight(ctx: AuditContext) -> list[Finding]:
    return [
        catalog.STR_ZERO_POINTS.finding(
            severity=Severity.WARNING,
            confidence=HIGH,
            message=f"{c.id} is worth 0 points and is not gating.",
            locations=[f"criterion:{c.id}"],
            evidence=["points: 0"],
        )
        for c in ctx.criteria
        if c.points == 0 and not c.gating
    ]


def _reference_outcomes(ctx: AuditContext) -> list[Finding]:
    reference = ctx.bundle.reference
    if reference is None:
        return []
    known = {c.id for c in ctx.criteria}
    return [
        catalog.STR_UNKNOWN_OUTCOME.finding(
            severity=Severity.ERROR,
            confidence=HIGH,
            message=f"reference.criterion_outcomes names {cid!r}, which is not in the rubric.",
            locations=[f"reference:{cid}"],
            evidence=[f"{cid}: {outcome}"],
        )
        for cid, outcome in reference.criterion_outcomes.items()
        if cid not in known
    ]
