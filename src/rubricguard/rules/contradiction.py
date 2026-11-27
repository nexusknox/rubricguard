"""Contradictions between criteria, between the rubric and the task, and within the task."""

from __future__ import annotations

from itertools import combinations

from rubricguard import catalog
from rubricguard.catalog import Rule
from rubricguard.claims import Claim, build_claims, differ_in_numbers
from rubricguard.context import AuditContext
from rubricguard.findings import Confidence, Finding, Severity
from rubricguard.text import overlap

POLARITY_MATCH = 0.8
"""Share of terms two statements must share to count as the same behaviour."""


def check(ctx: AuditContext) -> list[Finding]:
    out: list[Finding] = []
    for a, b in combinations(build_claims(ctx), 2):
        if a.is_task and b.is_task:
            numeric_rule = polarity_rule = catalog.CON_TASK_SELF
        elif a.is_task or b.is_task:
            numeric_rule, polarity_rule = catalog.CON_TASK_BOUNDS, catalog.CON_TASK_POLARITY
        else:
            numeric_rule, polarity_rule = catalog.CON_CRITERIA_BOUNDS, catalog.CON_CRITERIA_POLARITY
        severity = Severity.WARNING if a.is_task and b.is_task else Severity.ERROR
        out += _numeric(numeric_rule, severity, a, b)
        out += _polarity(polarity_rule, severity, a, b)
    return out


def _name(claim: Claim) -> str:
    return claim.location.split(":", 1)[1] if claim.kind != "prohibited" else "a prohibition"


def _numeric(rule: Rule, severity: Severity, a: Claim, b: Claim) -> list[Finding]:
    out = []
    for x in a.bounds:
        for y in b.bounds:
            if x.dimension != y.dimension or not (x.subject & y.subject):
                continue
            if not x.interval.disjoint(y.interval):
                continue
            out.append(
                rule.finding(
                    severity=severity,
                    confidence=Confidence.MEDIUM,
                    message=f"{_name(a)} requires {x.interval.describe(x.base_unit)} "
                    f"({x.phrase!r}) but {_name(b)} requires "
                    f"{y.interval.describe(y.base_unit)} ({y.phrase!r}) for the same "
                    f"quantity ({', '.join(sorted(x.subject & y.subject))}).",
                    locations=[a.location, b.location],
                    evidence=[a.text, b.text],
                )
            )
    return out


def _polarity(rule: Rule, severity: Severity, a: Claim, b: Claim) -> list[Finding]:
    if a.desired == b.desired:
        return []
    if a.bounds and b.bounds:
        return []  # numeric statements are compared by their bounds, not their wording
    shared = a.terms & b.terms
    if len(shared) < 2 or overlap(a.terms, b.terms) < POLARITY_MATCH:
        return []
    if differ_in_numbers(a.terms, b.terms):
        return []
    # One statement's terms contained in the other's is a strong match.
    strong = overlap(a.terms, b.terms) == 1.0
    wants, avoids = (a, b) if a.desired else (b, a)
    return [
        rule.finding(
            severity=severity if strong else Severity.WARNING,
            confidence=Confidence.MEDIUM if strong else Confidence.LOW,
            message=f"{_name(wants)} wants {wants.text!r}; {_name(avoids)} wants the "
            f"opposite ({avoids.text!r}).",
            locations=[a.location, b.location],
            evidence=[a.text, b.text],
        )
    ]
