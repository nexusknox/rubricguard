"""How a criterion can be verified: by a test, by checking a concrete condition, or only
by grader judgement."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from rubricguard.bundle import Criterion, CriterionKind, TestSuite, VerificationMethod
from rubricguard.signals import anchors, surface_evidence


class Verifiability(StrEnum):
    AUTOMATED = "automated"
    """Linked to tests that exist."""
    CHECKABLE = "checkable"
    """States a concrete condition (value, literal, identifier) a grader can check."""
    JUDGMENT = "judgment"
    """Depends on grader opinion; expect disagreement between graders."""


class CriterionProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    criterion_id: str
    kind: CriterionKind
    points: float
    gating: bool
    verifiability: Verifiability
    anchors: list[str]
    superficial: bool = False


def missing_tests(c: Criterion, tests: TestSuite | None) -> list[str]:
    if tests is None:
        return []
    known = {t.id for t in tests.inventory}
    return [t for t in c.verification.tests if t not in known]


def classify(c: Criterion, tests: TestSuite | None) -> Verifiability:
    method = c.verification.method
    if (
        method is not VerificationMethod.MANUAL
        and c.verification.tests
        and not missing_tests(c, tests)
    ):
        return Verifiability.AUTOMATED
    if any(not a.startswith("test:") for a in anchors(c)):
        return Verifiability.CHECKABLE
    return Verifiability.JUDGMENT


def profile_criteria(criteria: list[Criterion], tests: TestSuite | None) -> list[CriterionProfile]:
    return [
        CriterionProfile(
            criterion_id=c.id,
            kind=c.kind,
            points=c.points,
            gating=c.gating,
            verifiability=classify(c, tests),
            anchors=anchors(c),
            superficial=bool(
                surface_evidence(c, tests_protected=tests is not None and tests.protected)
            ),
        )
        for c in criteria
    ]
