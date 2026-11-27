"""Shared, precomputed facts about a bundle that the rule checks read."""

from __future__ import annotations

from dataclasses import dataclass

from rubricguard.bundle import AuditBundle, Criterion, CriterionKind
from rubricguard.junit import TestResults


@dataclass(frozen=True)
class AuditContext:
    bundle: AuditBundle
    test_results: TestResults | None = None

    @property
    def criteria(self) -> list[Criterion]:
        return self.bundle.rubric.criteria

    @property
    def requirement_ids(self) -> set[str]:
        return {r.id for r in self.bundle.task.requirements}

    def points(self, kind: CriterionKind) -> float:
        return sum(c.points for c in self.criteria if c.kind is kind)


def fmt_points(value: float) -> str:
    return f"{value:g}"
