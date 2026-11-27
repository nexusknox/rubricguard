"""Ambiguity: wording that different graders will interpret differently."""

from __future__ import annotations

from rubricguard import catalog
from rubricguard.bundle import Criterion
from rubricguard.context import AuditContext
from rubricguard.findings import Confidence, Finding, Severity
from rubricguard.signals import (
    AND_OR,
    COMPARATIVE,
    OPEN_LIST,
    VAGUE,
    anchors,
    criterion_text,
    matches,
)

HEAVY_SHARE = 0.25
"""A criterion worth at least this share of total_points is 'heavy': ambiguity there
changes outcomes, so it is escalated to an error."""


def _is_heavy(ctx: AuditContext, c: Criterion) -> bool:
    return c.gating or c.points >= HEAVY_SHARE * ctx.bundle.rubric.total_points


def check(ctx: AuditContext) -> list[Finding]:
    out: list[Finding] = []
    for c in ctx.criteria:
        text = criterion_text(c)
        where = [f"criterion:{c.id}"]
        has_anchor = bool(anchors(c))

        vague = matches(VAGUE, text)
        if vague and not has_anchor:
            heavy = _is_heavy(ctx, c)
            out.append(
                catalog.AMB_VAGUE.finding(
                    severity=Severity.ERROR if heavy else Severity.WARNING,
                    confidence=Confidence.MEDIUM,
                    message=f"{c.id} relies on {', '.join(repr(v) for v in vague)} and states "
                    "no measurable condition"
                    + (" (it is gating or carries a large share of the points)." if heavy else "."),
                    locations=where,
                    evidence=vague,
                )
            )
        if open_list := matches(OPEN_LIST, text):
            out.append(
                catalog.AMB_OPEN_LIST.finding(
                    severity=Severity.WARNING,
                    confidence=Confidence.MEDIUM,
                    message=f"{c.id} uses {', '.join(repr(v) for v in open_list)}; the "
                    "required items are not fully specified.",
                    locations=where,
                    evidence=open_list,
                )
            )
        if and_or := matches(AND_OR, text):
            out.append(
                catalog.AMB_AND_OR.finding(
                    severity=Severity.WARNING,
                    confidence=Confidence.HIGH,
                    message=f"{c.id} says 'and/or'.",
                    locations=where,
                    evidence=and_or,
                )
            )
        comparative = matches(COMPARATIVE, text)
        if comparative and " than " not in f" {text.lower()} " and not has_anchor:
            out.append(
                catalog.AMB_COMPARATIVE.finding(
                    severity=Severity.WARNING,
                    confidence=Confidence.MEDIUM,
                    message=f"{c.id} says {', '.join(repr(v) for v in comparative)} without "
                    "saying compared to what.",
                    locations=where,
                    evidence=comparative,
                )
            )
    return out
