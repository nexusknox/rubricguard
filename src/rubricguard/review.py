"""Human review of audit findings.

Reviewers record a decision per finding fingerprint. Reviews are applied to a fresh
audit of the current bundle, so a decision about a finding that no longer exists
(because the rubric changed) is reported as stale rather than silently reused.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from rubricguard.bundle import StrictModel, Text, duplicates
from rubricguard.findings import AuditReport, Finding, FindingSource, Severity

Fingerprint = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]


class Decision(StrEnum):
    CONFIRMED = "confirmed"
    """A real problem that must be fixed before the rubric is used."""
    DISMISSED = "dismissed"
    """A false alarm. Requires a rationale."""
    ACCEPTED_RISK = "accepted_risk"
    """A real problem the reviewer accepts. Requires a rationale; not allowed for critical."""


class ReviewDecision(StrictModel):
    fingerprint: Fingerprint
    decision: Decision
    reviewer: Text
    rationale: Text | None = None
    rule_id: str | None = Field(
        default=None, description="Optional; if given it must match the finding's rule."
    )

    @model_validator(mode="after")
    def _rationale_required(self) -> ReviewDecision:
        if self.decision is not Decision.CONFIRMED and not self.rationale:
            raise ValueError(f"a '{self.decision}' decision needs a rationale")
        return self


class ReviewFile(StrictModel):
    version: Literal[1] = 1
    decisions: list[ReviewDecision] = Field(default_factory=list)

    @model_validator(mode="after")
    def _one_decision_per_finding(self) -> ReviewFile:
        dupes = duplicates([d.fingerprint for d in self.decisions])
        if dupes:
            raise ValueError(f"more than one decision for fingerprint(s): {', '.join(dupes)}")
        return self


class ReviewStatus(StrEnum):
    APPROVED = "approved"
    """No critical/error finding is confirmed or unreviewed."""
    CHANGES_REQUIRED = "changes_required"
    """At least one critical/error finding was confirmed by a reviewer."""
    PENDING_REVIEW = "pending_review"
    """At least one critical/error finding has no valid decision yet."""


class ReviewedFinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    finding: Finding
    decision: ReviewDecision | None = None


class ReviewOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_id: str
    rubric_id: str
    status: ReviewStatus
    findings: list[ReviewedFinding]
    stale: list[ReviewDecision]
    problems: list[str]


_BLOCKING = {Severity.CRITICAL, Severity.ERROR}


def _validate(decision: ReviewDecision, finding: Finding) -> str | None:
    if decision.rule_id is not None and decision.rule_id != finding.rule_id:
        return (
            f"{decision.fingerprint}: decision names {decision.rule_id} but the finding is "
            f"{finding.rule_id}; decision ignored"
        )
    if decision.decision is Decision.ACCEPTED_RISK and finding.severity is Severity.CRITICAL:
        return (
            f"{decision.fingerprint}: critical findings cannot be accepted as a risk "
            f"({finding.rule_id}); decision ignored"
        )
    return None


def apply_reviews(report: AuditReport, reviews: ReviewFile) -> ReviewOutcome:
    by_fingerprint = {d.fingerprint: d for d in reviews.decisions}
    findings = [*report.findings, *report.advisory_findings]
    known = {f.fingerprint for f in findings}
    problems: list[str] = []
    reviewed: list[ReviewedFinding] = []
    for finding in findings:
        decision = by_fingerprint.get(finding.fingerprint)
        if decision is not None and (problem := _validate(decision, finding)):
            problems.append(problem)
            decision = None
        reviewed.append(ReviewedFinding(finding=finding, decision=decision))

    blocking = [
        r
        for r in reviewed
        if r.finding.source is FindingSource.DETERMINISTIC and r.finding.severity in _BLOCKING
    ]
    if any(r.decision is not None and r.decision.decision is Decision.CONFIRMED for r in blocking):
        status = ReviewStatus.CHANGES_REQUIRED
    elif any(r.decision is None for r in blocking):
        status = ReviewStatus.PENDING_REVIEW
    else:
        status = ReviewStatus.APPROVED

    return ReviewOutcome(
        task_id=report.task_id,
        rubric_id=report.rubric_id,
        status=status,
        findings=reviewed,
        stale=[d for d in reviews.decisions if d.fingerprint not in known],
        problems=problems,
    )
