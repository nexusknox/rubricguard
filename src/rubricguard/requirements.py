"""Resolve the task's requirements: explicit ones as given, or extracted from prose.

Extraction looks for normative wording ("must", "should", "never", ...). It is a
heuristic, and everything downstream that depends on an extracted requirement
reports reduced confidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from rubricguard.bundle import RequirementLevel, Task
from rubricguard.text import statements

_NEGATIVE = re.compile(
    r"\b(must not|mustn't|shall not|should not|shouldn't|may not|never|do not|don't|"
    r"does not|cannot|can't|is not allowed|are not allowed|forbidden|prohibited)\b",
    re.IGNORECASE,
)
_MUST = re.compile(
    r"\b(must|shall|required to|is required|are required|needs? to|has to|have to|never|"
    r"cannot|forbidden|prohibited|not allowed)\b",
    re.IGNORECASE,
)
_SHOULD = re.compile(r"\b(should|shouldn't|recommended|ideally)\b", re.IGNORECASE)
_MAY = re.compile(r"\b(may|optionally|optional|is allowed to|are allowed to)\b", re.IGNORECASE)


@dataclass(frozen=True)
class ResolvedRequirement:
    id: str
    text: str
    level: RequirementLevel
    extracted: bool
    negative: bool
    """True for a prohibition ('must not log tokens')."""


def classify(statement: str) -> tuple[RequirementLevel, bool] | None:
    """Return (level, negative) for a normative statement, or None if it is not one."""
    negative = bool(_NEGATIVE.search(statement))
    if _SHOULD.search(statement):
        return RequirementLevel.SHOULD, negative
    if _MUST.search(statement):
        return RequirementLevel.MUST, negative
    if negative:  # "do not ..." without a modal is still a prohibition
        return RequirementLevel.MUST, True
    if _MAY.search(statement):
        return RequirementLevel.MAY, False
    return None


def normative_statements(text: str) -> list[tuple[str, RequirementLevel, bool]]:
    out = []
    for statement in statements(text):
        result = classify(statement)
        if result is not None:
            out.append((statement, *result))
    return out


def resolve_requirements(task: Task) -> tuple[ResolvedRequirement, ...]:
    if task.requirements:
        return tuple(
            ResolvedRequirement(
                id=r.id,
                text=r.text,
                level=r.level,
                extracted=False,
                negative=bool(_NEGATIVE.search(r.text)),
            )
            for r in task.requirements
        )
    return tuple(
        ResolvedRequirement(id=f"X{i}", text=text, level=level, extracted=True, negative=neg)
        for i, (text, level, neg) in enumerate(normative_statements(task.description), start=1)
    )
