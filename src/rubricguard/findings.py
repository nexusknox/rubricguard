"""Finding and report models: the output contract of an audit."""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, computed_field

from rubricguard.coverage import CoverageRow
from rubricguard.verifiability import CriterionProfile


class Severity(StrEnum):
    CRITICAL = "critical"
    """The rubric cannot do its job: it is unpassable, or trivially passable."""
    ERROR = "error"
    """A defect that will mis-grade some submissions."""
    WARNING = "warning"
    """A likely problem that needs a human decision."""
    INFO = "info"
    """Context worth knowing; never blocks."""

    @property
    def rank(self) -> int:
        return _SEVERITY_RANK[self]


_SEVERITY_RANK = {Severity.CRITICAL: 0, Severity.ERROR: 1, Severity.WARNING: 2, Severity.INFO: 3}


class Confidence(StrEnum):
    HIGH = "high"
    """Follows from explicit data or arithmetic; a false alarm means the input is wrong."""
    MEDIUM = "medium"
    """Follows from a pattern or keyword heuristic that is usually, not always, right."""
    LOW = "low"
    """A weak signal; worth a look, expect false alarms."""


class Category(StrEnum):
    STRUCTURE = "structure"
    ALIGNMENT = "alignment"
    CONTRADICTION = "contradiction"
    AMBIGUITY = "ambiguity"
    VERIFIABILITY = "verifiability"
    FALSE_POSITIVE_RISK = "false_positive_risk"
    FALSE_NEGATIVE_RISK = "false_negative_risk"
    ADVISORY = "advisory"


class FindingSource(StrEnum):
    DETERMINISTIC = "deterministic"
    ADVISORY = "advisory"
    """Produced by an optional analyser such as an LLM. Never affects the verdict."""


class Verdict(StrEnum):
    PASS = "pass"  # noqa: S105 - enum value
    NEEDS_REVIEW = "needs_review"
    FAIL = "fail"


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str
    category: Category
    severity: Severity
    confidence: Confidence
    title: str
    message: str = Field(description="What was found, specific to this rubric.")
    explanation: str = Field(description="Why it matters for grading.")
    suggestion: str = Field(description="How to fix it.")
    locations: tuple[str, ...] = ()
    evidence: tuple[str, ...] = ()
    source: FindingSource = FindingSource.DETERMINISTIC

    @computed_field  # type: ignore[prop-decorator]
    @property
    def fingerprint(self) -> str:
        """Stable identity used by human review. It changes when the evidence changes,
        so a review decision never silently carries over to a different problem."""
        payload = json.dumps(
            [self.rule_id, sorted(self.locations), list(self.evidence)], ensure_ascii=True
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def sort_key(self) -> tuple[int, str, tuple[str, ...]]:
        return (self.severity.rank, self.rule_id, self.locations)


class AuditReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    tool: str = "rubricguard"
    tool_version: str
    task_id: str
    rubric_id: str
    verdict: Verdict
    counts: dict[Severity, int]
    findings: list[Finding]
    coverage: list[CoverageRow] = Field(default_factory=list)
    criteria: list[CriterionProfile] = Field(default_factory=list)
    advisory_findings: list[Finding] = Field(default_factory=list)
    advisory_errors: list[str] = Field(default_factory=list)


def verdict_for(findings: list[Finding]) -> Verdict:
    severities = {f.severity for f in findings if f.source is FindingSource.DETERMINISTIC}
    if severities & {Severity.CRITICAL, Severity.ERROR}:
        return Verdict.FAIL
    if Severity.WARNING in severities:
        return Verdict.NEEDS_REVIEW
    return Verdict.PASS
