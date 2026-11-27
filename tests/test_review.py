from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from rubricguard import catalog
from rubricguard.cli import EXIT_FINDINGS, EXIT_INPUT, EXIT_OK, main
from rubricguard.findings import AuditReport, Confidence, FindingSource, Severity
from rubricguard.review import ReviewFile, ReviewStatus, apply_reviews

from helpers import audit_data


def _decide(report: AuditReport, rule_id: str, decision: str, **extra: Any) -> dict[str, Any]:
    finding = next(f for f in report.findings if f.rule_id == rule_id)
    return {"fingerprint": finding.fingerprint, "decision": decision, "reviewer": "kim", **extra}


def _reviews(*decisions: dict[str, Any]) -> ReviewFile:
    return ReviewFile.model_validate({"decisions": list(decisions)})


@pytest.fixture
def flawed(bundle_data: dict[str, Any]) -> AuditReport:
    """One error (dangling link) and one warning (zero-point criterion)."""
    bundle_data["rubric"]["criteria"][1]["covers"] = ["R2", "R9"]
    bundle_data["rubric"]["criteria"].append(
        {"id": "C3", "text": "Returns `x`", "points": 0, "covers": ["R1"]}
    )
    report = audit_data(bundle_data)
    assert [f.rule_id for f in report.findings] == ["RG-STR-001", "RG-STR-005"]
    return report


def test_unreviewed_errors_leave_review_pending(flawed: AuditReport) -> None:
    outcome = apply_reviews(flawed, _reviews())
    assert outcome.status is ReviewStatus.PENDING_REVIEW
    assert [r.decision for r in outcome.findings] == [None, None]


def test_clean_report_is_approved_without_decisions(bundle_data: dict[str, Any]) -> None:
    assert apply_reviews(audit_data(bundle_data), _reviews()).status is ReviewStatus.APPROVED


def test_confirmed_error_requires_changes(flawed: AuditReport) -> None:
    outcome = apply_reviews(flawed, _reviews(_decide(flawed, "RG-STR-001", "confirmed")))
    assert outcome.status is ReviewStatus.CHANGES_REQUIRED


def test_dismissed_error_with_rationale_approves_and_warnings_do_not_block(
    flawed: AuditReport,
) -> None:
    decision = _decide(flawed, "RG-STR-001", "dismissed", rationale="R9 lands next sprint")
    outcome = apply_reviews(flawed, _reviews(decision))
    assert outcome.status is ReviewStatus.APPROVED
    assert outcome.findings[1].decision is None  # the unreviewed warning is still listed


@pytest.mark.parametrize("decision", ["dismissed", "accepted_risk"])
def test_non_confirming_decisions_need_a_rationale(flawed: AuditReport, decision: str) -> None:
    with pytest.raises(ValidationError, match="needs a rationale"):
        _reviews(_decide(flawed, "RG-STR-001", decision))


def test_review_file_validation(flawed: AuditReport) -> None:
    d = _decide(flawed, "RG-STR-001", "confirmed")
    with pytest.raises(ValidationError, match="more than one decision"):
        _reviews(d, d)
    with pytest.raises(ValidationError, match="should match pattern"):
        _reviews({**d, "fingerprint": "not-a-fingerprint"})
    with pytest.raises(ValidationError, match="Extra inputs"):
        _reviews({**d, "severity": "info"})  # reviewers cannot rewrite severities


def test_critical_findings_cannot_be_accepted_as_risk(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["pass_threshold"] = 50  # unreachable: critical
    report = audit_data(bundle_data)
    decision = _decide(report, "RG-STR-003", "accepted_risk", rationale="ship it")
    outcome = apply_reviews(report, _reviews(decision))
    assert outcome.status is ReviewStatus.PENDING_REVIEW
    assert "cannot be accepted as a risk" in outcome.problems[0]
    assert outcome.findings[0].decision is None


def test_rule_id_mismatch_is_rejected(flawed: AuditReport) -> None:
    decision = {
        **_decide(flawed, "RG-STR-001", "dismissed", rationale="x"),
        "rule_id": "RG-STR-002",
    }
    outcome = apply_reviews(flawed, _reviews(decision))
    assert outcome.status is ReviewStatus.PENDING_REVIEW
    assert "names RG-STR-002 but the finding is RG-STR-001" in outcome.problems[0]


def test_decisions_go_stale_when_the_finding_changes(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"][1]["covers"] = ["R2", "R9"]
    before = audit_data(bundle_data)
    decision = _decide(before, "RG-STR-001", "dismissed", rationale="R9 is coming")

    bundle_data["rubric"]["criteria"][1]["covers"] = ["R2", "R8"]  # a different problem now
    outcome = apply_reviews(audit_data(bundle_data), _reviews(decision))
    assert outcome.status is ReviewStatus.PENDING_REVIEW
    assert [d.fingerprint for d in outcome.stale] == [decision["fingerprint"]]


def test_advisory_findings_never_block_approval(bundle_data: dict[str, Any]) -> None:
    report = audit_data(bundle_data)
    advisory = catalog.STR_UNPASSABLE.finding(
        severity=Severity.CRITICAL, confidence=Confidence.LOW, message="model thinks so"
    ).model_copy(update={"source": FindingSource.ADVISORY})
    report = report.model_copy(update={"advisory_findings": [advisory]})
    outcome = apply_reviews(report, _reviews())
    assert outcome.status is ReviewStatus.APPROVED
    assert outcome.findings[0].finding.source is FindingSource.ADVISORY


def _files(tmp_path: Path, bundle: dict[str, Any], reviews: dict[str, Any]) -> list[str]:
    (tmp_path / "b.yaml").write_text(yaml.safe_dump(bundle), encoding="utf-8")
    (tmp_path / "r.yaml").write_text(yaml.safe_dump(reviews), encoding="utf-8")
    return ["review", str(tmp_path / "b.yaml"), "--reviews", str(tmp_path / "r.yaml")]


def test_review_cli(
    tmp_path: Path, bundle_data: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    bundle_data["rubric"]["criteria"][1]["covers"] = ["R2", "R9"]
    report = audit_data(bundle_data)
    args = _files(tmp_path, bundle_data, {"decisions": []})
    assert main(args) == EXIT_FINDINGS
    assert "**Review status: PENDING REVIEW**" in capsys.readouterr().out

    reviews = {"decisions": [_decide(report, "RG-STR-001", "dismissed", rationale="known")]}
    args = _files(tmp_path, bundle_data, reviews)
    assert main(args) == EXIT_OK
    out = capsys.readouterr().out
    assert "| dismissed | kim | known |" in out

    args = _files(tmp_path, bundle_data, {"decisions": [{"decision": "confirmed"}]})
    assert main(args) == EXIT_INPUT
    assert "decisions[0].fingerprint: Field required" in capsys.readouterr().err
