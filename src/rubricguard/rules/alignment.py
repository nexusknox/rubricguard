"""Task-to-criterion alignment and missing-requirement detection."""

from __future__ import annotations

from rubricguard import catalog
from rubricguard.bundle import CriterionKind, RequirementLevel
from rubricguard.context import AuditContext, fmt_points
from rubricguard.coverage import CoverageRow, criterion_terms, infers
from rubricguard.findings import Confidence, Finding, Severity
from rubricguard.requirements import normative_statements
from rubricguard.text import overlap, terms

STATEMENT_MATCH = 0.5


def check(ctx: AuditContext) -> list[Finding]:
    return [
        *_uncovered(ctx),
        *_inferred_only(ctx),
        *_orphans(ctx),
        *_unlisted_statements(ctx),
        *_weight_inversion(ctx),
    ]


def _uncovered(ctx: AuditContext) -> list[Finding]:
    out = []
    for row in ctx.coverage:
        if row.covered or row.level is RequirementLevel.MAY:
            continue
        extracted = row.source == "extracted"
        certain = ctx.fully_linked and not extracted
        confidence = Confidence.HIGH if certain else Confidence.MEDIUM
        if row.level is RequirementLevel.MUST:
            rule = catalog.ALN_UNCOVERED_MUST
            severity = Severity.WARNING if extracted else Severity.ERROR
        else:
            rule = catalog.ALN_UNCOVERED_SHOULD
            severity = Severity.INFO if extracted else Severity.WARNING
        how = (
            "No criterion links to it."
            if certain
            else "No criterion links to it or mentions enough of its wording."
        )
        origin = " (extracted from the task description)" if extracted else ""
        out.append(
            rule.finding(
                severity=severity,
                confidence=confidence,
                message=f"{row.requirement_id}{origin}: {row.text!r}. {how}",
                locations=[f"requirement:{row.requirement_id}"],
                evidence=[row.text],
            )
        )
    return out


def _inferred_only(ctx: AuditContext) -> list[Finding]:
    return [
        catalog.ALN_INFERRED_ONLY.finding(
            severity=Severity.INFO,
            confidence=Confidence.MEDIUM,
            message=f"{row.requirement_id} appears to be assessed by "
            f"{', '.join(row.inferred)}, but no criterion links to it.",
            locations=[
                f"requirement:{row.requirement_id}",
                *(f"criterion:{c}" for c in row.inferred),
            ],
            evidence=[row.text],
        )
        for row in ctx.coverage
        if row.inferred and not row.explicit
    ]


def _orphans(ctx: AuditContext) -> list[Finding]:
    if not ctx.requirements:
        return []  # nothing to align against; reported nowhere rather than everywhere
    prohibited = [terms(p) for p in ctx.bundle.task.prohibited]
    out = []
    for c in ctx.criteria:
        if c.covers or any(infers(c, r) for r in ctx.requirements):
            continue
        c_terms = criterion_terms(c)
        if any(overlap(c_terms, p) >= STATEMENT_MATCH for p in prohibited):
            continue  # a penalty for a prohibited behaviour is aligned with the task
        severity = Severity.WARNING if c.kind is CriterionKind.REQUIRED else Severity.INFO
        out.append(
            catalog.ALN_ORPHAN_CRITERION.finding(
                severity=severity,
                confidence=Confidence.MEDIUM,
                message=f"{c.id} ({c.kind}, {fmt_points(c.points)} pts) has no `covers` link "
                "and shares too little wording with any requirement to infer one.",
                locations=[f"criterion:{c.id}"],
                evidence=[c.text],
            )
        )
    return out


def _unlisted_statements(ctx: AuditContext) -> list[Finding]:
    task = ctx.bundle.task
    if ctx.requirements_extracted:
        return []  # the statements *are* the requirement list
    listed = [terms(r.text) for r in task.requirements] + [terms(p) for p in task.prohibited]
    out = []
    for statement, level, _negative in normative_statements(task.description):
        s_terms = terms(statement)
        if any(overlap(s_terms, known) >= STATEMENT_MATCH for known in listed):
            continue
        out.append(
            catalog.ALN_UNLISTED_STATEMENT.finding(
                severity=Severity.WARNING if level is RequirementLevel.MUST else Severity.INFO,
                confidence=Confidence.MEDIUM,
                message=f"The description says {statement!r} ({level}), but no listed "
                "requirement or prohibition matches it.",
                locations=["task.description"],
                evidence=[statement],
            )
        )
    return out


def _weight_inversion(ctx: AuditContext) -> list[Finding]:
    levels = {r.id: r.level for r in ctx.requirements}
    must_points: list[tuple[float, str]] = []
    optional: list[tuple[float, str]] = []
    for c in ctx.criteria:
        if c.kind is not CriterionKind.REQUIRED or not c.covers:
            continue
        covered = [levels[r] for r in c.covers if r in levels]
        if not covered:
            continue
        if RequirementLevel.MUST in covered:
            must_points.append((c.points, c.id))
        else:
            optional.append((c.points, c.id))
    if not must_points:
        return []
    lowest, lowest_id = min(must_points)
    return [
        catalog.ALN_WEIGHT_INVERSION.finding(
            severity=Severity.WARNING,
            confidence=Confidence.HIGH,
            message=f"{cid} covers only optional requirements but is worth {fmt_points(points)} "
            f"pts, more than {lowest_id} ({fmt_points(lowest)} pts), which covers a "
            "mandatory one.",
            locations=[f"criterion:{cid}", f"criterion:{lowest_id}"],
            evidence=[f"{cid}={fmt_points(points)}", f"{lowest_id}={fmt_points(lowest)}"],
        )
        for points, cid in sorted(optional, key=lambda p: p[1])
        if points > lowest
    ]


__all__ = ["CoverageRow", "check"]
