"""Shared, precomputed facts about a bundle that the rule checks read."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from rubricguard.bundle import AuditBundle, Criterion, CriterionKind
from rubricguard.coverage import CoverageRow, compute_coverage
from rubricguard.junit import TestResults
from rubricguard.requirements import ResolvedRequirement, resolve_requirements


@dataclass(frozen=True)
class AuditContext:
    bundle: AuditBundle
    test_results: TestResults | None = None

    @property
    def criteria(self) -> list[Criterion]:
        return self.bundle.rubric.criteria

    @cached_property
    def requirements(self) -> tuple[ResolvedRequirement, ...]:
        return resolve_requirements(self.bundle.task)

    @property
    def requirements_extracted(self) -> bool:
        return not self.bundle.task.requirements

    @property
    def requirement_ids(self) -> set[str]:
        return {r.id for r in self.bundle.task.requirements}

    @cached_property
    def coverage(self) -> list[CoverageRow]:
        return compute_coverage(self.requirements, self.criteria)

    @property
    def fully_linked(self) -> bool:
        """Every criterion declares what it covers, so missing coverage is certain."""
        return all(c.covers for c in self.criteria)

    def points(self, kind: CriterionKind) -> float:
        return sum(c.points for c in self.criteria if c.kind is kind)


def fmt_points(value: float) -> str:
    return f"{value:g}"
