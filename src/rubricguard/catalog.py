"""The rule catalog: one entry per rule id, with the explanation shown in reports.

Keeping explanations here (rather than inline in each check) means every finding
for a rule explains itself the same way, and the docs can be checked against
this single list.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from rubricguard.findings import Category, Confidence, Finding, Severity


@dataclass(frozen=True)
class Rule:
    id: str
    category: Category
    title: str
    explanation: str
    suggestion: str

    def finding(
        self,
        *,
        severity: Severity,
        confidence: Confidence,
        message: str,
        locations: Iterable[str] = (),
        evidence: Iterable[str] = (),
        suggestion: str | None = None,
    ) -> Finding:
        return Finding(
            rule_id=self.id,
            category=self.category,
            severity=severity,
            confidence=confidence,
            title=self.title,
            message=message,
            explanation=self.explanation,
            suggestion=suggestion or self.suggestion,
            locations=tuple(locations),
            evidence=tuple(evidence),
        )


RULES: dict[str, Rule] = {}


def _rule(id: str, category: Category, title: str, explanation: str, suggestion: str) -> Rule:
    if id in RULES:
        raise ValueError(f"duplicate rule id {id}")
    RULES[id] = Rule(id, category, title, explanation, suggestion)
    return RULES[id]


S = Category.STRUCTURE

STR_DANGLING_COVERS = _rule(
    "RG-STR-001",
    S,
    "Criterion links to an unknown requirement",
    "A coverage link that points nowhere makes the requirement look assessed when "
    "nothing assesses it, and hides which requirement the author meant.",
    "Fix the requirement id in `covers`, or add the missing requirement to the task.",
)
STR_POINTS_SUM = _rule(
    "RG-STR-002",
    S,
    "Required criteria do not add up to total_points",
    "Scores are reported against total_points. If the required criteria sum to something "
    "else, percentages and the pass threshold mean something other than the author intended.",
    "Make total_points equal the sum of required criteria, or rebalance the criteria.",
)
STR_UNPASSABLE = _rule(
    "RG-STR-003",
    S,
    "Pass threshold is unreachable",
    "No submission, however good, can reach the threshold, so every submission fails.",
    "Lower pass_threshold to at most the points a perfect submission can earn.",
)
STR_THRESHOLD_NEEDS_BONUS = _rule(
    "RG-STR-004",
    S,
    "Passing requires bonus points",
    "A submission that meets every required criterion still fails; bonus work becomes "
    "mandatory without saying so.",
    "Lower pass_threshold to at most total_points, or make the bonus criteria required.",
)
STR_ZERO_POINTS = _rule(
    "RG-STR-005",
    S,
    "Criterion carries no weight",
    "A non-gating criterion worth zero points cannot change any outcome, so graders may "
    "spend effort on it while it has no effect.",
    "Give it points, make it gating, or remove it.",
)
STR_UNKNOWN_OUTCOME = _rule(
    "RG-STR-006",
    S,
    "Reference outcome for an unknown criterion",
    "The reference solution's expected outcomes name a criterion that is not in the rubric, "
    "usually a renamed or deleted criterion, so the reference check is incomplete.",
    "Update reference.criterion_outcomes to use the rubric's criterion ids.",
)
STR_TEST_UNKNOWN_REQUIREMENT = _rule(
    "RG-STR-007",
    S,
    "Test links to an unknown requirement",
    "The test inventory claims coverage of a requirement the task does not define.",
    "Fix the requirement id in the test's `covers` list.",
)
