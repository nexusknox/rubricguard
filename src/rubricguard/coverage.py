"""Requirement-to-criterion coverage.

Explicit ``covers`` links are authoritative. A criterion with no links at all may
be matched to requirements by shared terms ("inferred"), which is reported with
lower confidence. A criterion that has links is never inferred to cover anything
else: the author has said what it assesses.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from rubricguard.bundle import Criterion, RequirementLevel
from rubricguard.requirements import ResolvedRequirement
from rubricguard.text import containment, terms

INFERRED_THRESHOLD = 0.5
"""Share of a requirement's terms a criterion must mention to be inferred as covering it."""


class RequirementSource(StrEnum):
    GIVEN = "given"
    EXTRACTED = "extracted"


class CoverageRow(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    requirement_id: str
    text: str
    level: RequirementLevel
    source: RequirementSource
    negative: bool
    explicit: list[str]
    inferred: list[str]

    @property
    def covered(self) -> bool:
        return bool(self.explicit or self.inferred)


def criterion_terms(c: Criterion) -> frozenset[str]:
    return terms(f"{c.text} {c.pass_condition or ''}")


def infers(c: Criterion, r: ResolvedRequirement) -> bool:
    req_terms = terms(r.text)
    shared = req_terms & criterion_terms(c)
    # Require two shared terms unless the requirement itself is tiny.
    if len(shared) < min(2, len(req_terms)):
        return False
    return containment(req_terms, criterion_terms(c)) >= INFERRED_THRESHOLD


def compute_coverage(
    requirements: tuple[ResolvedRequirement, ...], criteria: list[Criterion]
) -> list[CoverageRow]:
    rows = []
    for r in requirements:
        explicit = [c.id for c in criteria if r.id in c.covers]
        inferred = [c.id for c in criteria if not c.covers and infers(c, r)]
        rows.append(
            CoverageRow(
                requirement_id=r.id,
                text=r.text,
                level=r.level,
                source=RequirementSource.EXTRACTED if r.extracted else RequirementSource.GIVEN,
                negative=r.negative,
                explicit=explicit,
                inferred=inferred,
            )
        )
    return rows
