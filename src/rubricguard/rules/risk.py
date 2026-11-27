"""False-positive risk (a bad solution passes) and false-negative risk (a good one fails)."""

from __future__ import annotations

import re

from rubricguard import catalog
from rubricguard.bundle import Criterion, CriterionKind, Outcome, RequirementLevel
from rubricguard.claims import polarity_terms
from rubricguard.context import AuditContext, fmt_points
from rubricguard.coverage import criterion_terms
from rubricguard.findings import Confidence, Finding, Severity
from rubricguard.junit import TestStatus
from rubricguard.signals import TESTS_PASS, criterion_text, surface_evidence
from rubricguard.text import overlap, terms

SUPERFICIAL_SHARE_LIMIT = 0.3
PROHIBITION_MATCH = 0.5
HIGH, MEDIUM = Confidence.HIGH, Confidence.MEDIUM
REQUIRED, BONUS, PENALTY = CriterionKind.REQUIRED, CriterionKind.BONUS, CriterionKind.PENALTY


def check(ctx: AuditContext) -> list[Finding]:
    return [
        *_superficial(ctx),
        *_editable_tests(ctx),
        *_unpunished_prohibitions(ctx),
        *_must_not_gating(ctx),
        *_zero_threshold(ctx),
        *_reference(ctx),
        *_implementation_detail(ctx),
        *_exact_wording(ctx),
        *_optional_required(ctx),
    ]


def _protected(ctx: AuditContext) -> bool:
    return ctx.bundle.tests is not None and ctx.bundle.tests.protected


# -- false positives ----------------------------------------------------------


def _superficial(ctx: AuditContext) -> list[Finding]:
    rubric = ctx.bundle.rubric
    surface = {
        c.id: ev
        for c in ctx.criteria
        if c.kind is not PENALTY and (ev := surface_evidence(c, tests_protected=_protected(ctx)))
    }
    if not surface:
        return []
    ceiling = sum(c.points for c in ctx.criteria if c.id in surface)
    blockers = [
        c.id for c in ctx.criteria if c.gating and c.kind is REQUIRED and c.id not in surface
    ]
    locations = [f"criterion:{cid}" for cid in surface]
    evidence = [f"{cid}: {', '.join(ev)}" for cid, ev in surface.items()]
    summary = (
        f"Surface-level criteria ({', '.join(surface)}) are worth {fmt_points(ceiling)} "
        f"pts; the pass threshold is {fmt_points(rubric.pass_threshold)}"
    )
    if 0 < rubric.pass_threshold <= ceiling and not blockers:
        return [
            catalog.FPR_SUPERFICIAL_PASS.finding(
                severity=Severity.CRITICAL,
                confidence=MEDIUM,
                locations=locations,
                evidence=evidence,
                message=summary + " and no gating criterion checks behaviour.",
            )
        ]
    if ceiling >= SUPERFICIAL_SHARE_LIMIT * rubric.total_points:
        blocked = f" (passing is blocked by gating {', '.join(blockers)})" if blockers else ""
        return [
            catalog.FPR_SUPERFICIAL_SHARE.finding(
                severity=Severity.WARNING,
                confidence=MEDIUM,
                locations=locations,
                evidence=evidence,
                message=summary + blocked + ".",
            )
        ]
    return []


def _editable_tests(ctx: AuditContext) -> list[Finding]:
    if _protected(ctx):
        return []
    out = []
    for c in ctx.criteria:
        if m := TESTS_PASS.search(criterion_text(c)):
            out.append(
                catalog.FPR_EDITABLE_TESTS.finding(
                    severity=Severity.ERROR,
                    confidence=MEDIUM,
                    locations=[f"criterion:{c.id}"],
                    message=f"{c.id} rewards {m.group(0)!r}, but the tests are not marked "
                    "protected, so the solver may be able to change them.",
                    evidence=[m.group(0)],
                )
            )
    return out


def _unpunished_prohibitions(ctx: AuditContext) -> list[Finding]:
    out = []
    for i, item in enumerate(ctx.bundle.task.prohibited, start=1):
        p_terms = terms(item)
        if any(
            _enforces_absence(c) and overlap(p_terms, criterion_terms(c)) >= PROHIBITION_MATCH
            for c in ctx.criteria
        ):
            continue
        out.append(
            catalog.FPR_UNPUNISHED_PROHIBITION.finding(
                severity=Severity.WARNING,
                confidence=MEDIUM,
                locations=[f"prohibited:{i}"],
                message=f"The task prohibits {item!r}, but no penalty or absence "
                "criterion checks for it.",
                evidence=[item],
            )
        )
    return out


def _enforces_absence(c: Criterion) -> bool:
    """Only a penalty, or a criterion that requires the behaviour's absence ('never logs
    tokens'), can enforce a prohibition. A criterion that rewards something merely
    mentioning the same nouns does not."""
    return c.kind is PENALTY or not polarity_terms(criterion_text(c))[0]


def _must_not_gating(ctx: AuditContext) -> list[Finding]:
    rubric = ctx.bundle.rubric
    if rubric.pass_threshold <= 0:
        return []  # reported by RG-FPR-006
    achievable = ctx.points(REQUIRED) + ctx.points(BONUS)
    failable: list[str] = []
    evidence: list[str] = []
    for r in ctx.requirements:
        if r.level is not RequirementLevel.MUST:
            continue
        covering = [c for c in ctx.criteria if r.id in c.covers]
        if not covering or any(c.gating for c in covering):
            continue
        # Failing the requirement forfeits the covering rewards and triggers covering penalties.
        remaining = achievable - sum(c.points for c in covering)
        if remaining >= rubric.pass_threshold:
            failable.append(r.id)
            evidence.append(f"{r.id}: {fmt_points(remaining)} pts still available")
    if not failable:
        return []
    return [
        catalog.FPR_MUST_NOT_GATING.finding(
            severity=Severity.WARNING,
            confidence=HIGH,
            locations=[f"requirement:{r}" for r in failable],
            evidence=evidence,
            message=f"A submission can fail everything covering {', '.join(failable)} and still "
            f"reach the pass threshold of {fmt_points(rubric.pass_threshold)}.",
        )
    ]


def _zero_threshold(ctx: AuditContext) -> list[Finding]:
    if ctx.bundle.rubric.pass_threshold > 0:
        return []
    return [
        catalog.FPR_ZERO_THRESHOLD.finding(
            severity=Severity.CRITICAL,
            confidence=HIGH,
            locations=["rubric"],
            message="pass_threshold is 0.",
            evidence=["pass_threshold=0"],
        )
    ]


# -- false negatives ----------------------------------------------------------


def reference_failures(ctx: AuditContext) -> dict[str, list[str]]:
    """Criteria the reference solution fails, with the evidence for each."""
    failures: dict[str, list[str]] = {}
    known = {c.id for c in ctx.criteria}
    if ctx.bundle.reference is not None:
        for cid, outcome in ctx.bundle.reference.criterion_outcomes.items():
            if cid in known and outcome is Outcome.FAIL:
                failures.setdefault(cid, []).append("declared outcome: fail")
    if ctx.test_results is not None:
        for c in ctx.criteria:
            for test_id in c.verification.tests:
                status = ctx.test_results.lookup(test_id)
                if status in {TestStatus.FAILED, TestStatus.ERROR}:
                    failures.setdefault(c.id, []).append(f"{test_id}: {status}")
    return failures


def _reference(ctx: AuditContext) -> list[Finding]:
    failures = reference_failures(ctx)
    if not failures:
        return []
    by_id = {c.id: c for c in ctx.criteria}
    out = []
    for cid, evidence in failures.items():
        c = by_id[cid]
        if c.kind is BONUS:
            continue  # a reference need not earn bonus points
        what = "triggers the penalty" if c.kind is PENALTY else "fails"
        out.append(
            catalog.FNR_REFERENCE_FAILS.finding(
                severity=Severity.ERROR,
                confidence=HIGH,
                locations=[f"criterion:{cid}"],
                message=f"The reference solution {what} {cid}.",
                evidence=evidence,
            )
        )
    rubric = ctx.bundle.rubric
    best = sum(c.points for c in ctx.criteria if c.kind is not PENALTY and c.id not in failures)
    best -= sum(c.points for c in ctx.criteria if c.kind is PENALTY and c.id in failures)
    failed_gates = [cid for cid in failures if by_id[cid].gating]
    if failed_gates or best < rubric.pass_threshold:
        reason = (
            f"it fails gating criteria {', '.join(failed_gates)}"
            if failed_gates
            else f"it can score at most {fmt_points(best)} of the "
            f"{fmt_points(rubric.pass_threshold)} needed"
        )
        out.append(
            catalog.FNR_REFERENCE_FAILS_RUBRIC.finding(
                severity=Severity.CRITICAL,
                confidence=HIGH,
                locations=["reference"],
                message=f"The reference solution cannot pass: {reason}.",
                evidence=[f"best_reference_score={fmt_points(best)}", *failed_gates],
            )
        )
    return out


_IMPLEMENTATION = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\buses?\s+(?:a |an |the )?(?P<detail>for[- ]loops?|while[- ]loops?|recursion|"
        r"list comprehensions?|generators?|dictionar(?:y|ies)|regex(?:es)?|"
        r"regular expressions?|`?[\w.]+`? (?:library|package|module|decorator|framework))",
        r"\b(?:variables?|parameters?|helpers?|class(?:es)?|methods?|functions?)\s+"
        r"(?:is |are )?(?:named|called)\s+(?P<detail>`?\w+`?)",
        r"\bin (?:a |one )?single (?P<detail>function|file|class|line)\b",
    )
]


def _task_terms(ctx: AuditContext) -> frozenset[str]:
    task = ctx.bundle.task
    parts = [task.description, *(r.text for r in task.requirements), *task.prohibited]
    return terms(" ".join(parts))


def _implementation_detail(ctx: AuditContext) -> list[Finding]:
    task_terms = _task_terms(ctx)
    out = []
    for c in ctx.criteria:
        if c.kind is not REQUIRED:
            continue
        for pattern in _IMPLEMENTATION:
            for m in pattern.finditer(criterion_text(c)):
                detail = m["detail"]
                detail_terms = terms(detail) - {"librari", "library", "packag", "modul"}
                if detail_terms & task_terms:
                    continue
                out.append(
                    catalog.FNR_IMPLEMENTATION_DETAIL.finding(
                        severity=Severity.ERROR if c.gating else Severity.WARNING,
                        confidence=MEDIUM,
                        locations=[f"criterion:{c.id}"],
                        message=f"{c.id} requires {m.group(0).strip()!r}; the task never mentions "
                        f"{detail!r}.",
                        evidence=[m.group(0).strip()],
                    )
                )
    return out


_EXACT = re.compile(r"\b(?:exact(?:ly)?|verbatim|word[- ]for[- ]word|identical(?:ly)?)\b", re.I)
_WORDING = re.compile(
    r"\b(?:message|string|text|wording|output|error|phrase|title|label)s?\b", re.I
)
_QUOTED = re.compile(r"`([^`]+)`|\"([^\"]+)\"")


def _exact_wording(ctx: AuditContext) -> list[Finding]:
    task_text = " ".join(
        [ctx.bundle.task.description, *(r.text for r in ctx.bundle.task.requirements)]
    )
    out = []
    for c in ctx.criteria:
        text = criterion_text(c)
        if not (_EXACT.search(text) and _WORDING.search(text)):
            continue
        literals = [a or b for a, b in _QUOTED.findall(text)]
        unspecified = [lit for lit in literals if lit not in task_text]
        if literals and not unspecified:
            continue
        detail = (
            f"the task does not contain {', '.join(repr(u) for u in unspecified)}"
            if unspecified
            else "the required text is not given anywhere"
        )
        out.append(
            catalog.FNR_EXACT_WORDING.finding(
                severity=Severity.WARNING,
                confidence=MEDIUM,
                locations=[f"criterion:{c.id}"],
                message=f"{c.id} requires exact wording, but {detail}.",
                evidence=unspecified or [c.text],
            )
        )
    return out


def _optional_required(ctx: AuditContext) -> list[Finding]:
    levels = {r.id: r.level for r in ctx.requirements}
    out = []
    for c in ctx.criteria:
        linked = [levels[r] for r in c.covers if r in levels]
        if c.kind is not REQUIRED or not linked:
            continue
        if all(level is RequirementLevel.MAY for level in linked):
            out.append(_optional_finding(c))
    return out


def _optional_finding(c: Criterion) -> Finding:
    return catalog.FNR_OPTIONAL_REQUIRED.finding(
        severity=Severity.ERROR if c.gating else Severity.WARNING,
        confidence=HIGH,
        locations=[f"criterion:{c.id}", *(f"requirement:{r}" for r in c.covers)],
        message=f"{c.id} is a required{' gating' if c.gating else ''} criterion, but it only "
        f"covers optional requirement(s) {', '.join(c.covers)}.",
        evidence=[f"covers: {', '.join(c.covers)}"],
    )
