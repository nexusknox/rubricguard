from __future__ import annotations

from typing import Any

import pytest

from rubricguard import catalog
from rubricguard.bundle import AuditBundle
from rubricguard.context import AuditContext
from rubricguard.engine import audit
from rubricguard.findings import (
    Confidence,
    Finding,
    FindingSource,
    Severity,
    Verdict,
    verdict_for,
)


def _finding(severity: Severity, *, evidence: tuple[str, ...] = ("e",)) -> Finding:
    return catalog.STR_ZERO_POINTS.finding(
        severity=severity,
        confidence=Confidence.HIGH,
        message="m",
        locations=["criterion:C1"],
        evidence=evidence,
    )


def test_unregistered_rule_ids_are_refused(bundle_data: dict[str, Any]) -> None:
    rogue = _finding(Severity.INFO).model_copy(update={"rule_id": "RG-NOPE-001"})
    with pytest.raises(RuntimeError, match="unregistered rule id"):
        audit(AuditBundle.model_validate(bundle_data), checks=[lambda _ctx: [rogue]])


def test_checks_cannot_emit_advisory_findings(bundle_data: dict[str, Any]) -> None:
    advisory = _finding(Severity.INFO).model_copy(update={"source": FindingSource.ADVISORY})
    with pytest.raises(RuntimeError, match="must emit deterministic"):
        audit(AuditBundle.model_validate(bundle_data), checks=[lambda _ctx: [advisory]])


def test_identical_findings_are_reported_once_and_sorted(bundle_data: dict[str, Any]) -> None:
    def check(_ctx: AuditContext) -> list[Finding]:
        return [
            _finding(Severity.INFO),
            _finding(Severity.CRITICAL, evidence=("x",)),
            _finding(Severity.INFO),
        ]

    report = audit(AuditBundle.model_validate(bundle_data), checks=[check])
    assert [f.severity for f in report.findings] == [Severity.CRITICAL, Severity.INFO]
    assert report.counts[Severity.INFO] == 1
    assert report.counts[Severity.WARNING] == 0


@pytest.mark.parametrize(
    ("severities", "verdict"),
    [
        ([], Verdict.PASS),
        ([Severity.INFO], Verdict.PASS),
        ([Severity.INFO, Severity.WARNING], Verdict.NEEDS_REVIEW),
        ([Severity.WARNING, Severity.ERROR], Verdict.FAIL),
        ([Severity.CRITICAL], Verdict.FAIL),
    ],
)
def test_verdict(severities: list[Severity], verdict: Verdict) -> None:
    assert verdict_for([_finding(s) for s in severities]) is verdict


def test_advisory_findings_never_affect_the_verdict() -> None:
    advisory = _finding(Severity.CRITICAL).model_copy(update={"source": FindingSource.ADVISORY})
    assert verdict_for([advisory]) is Verdict.PASS


def test_fingerprint_is_stable_and_tracks_evidence() -> None:
    a = _finding(Severity.ERROR)
    assert a.fingerprint == _finding(Severity.WARNING).fingerprint  # severity is not identity
    assert a.fingerprint != _finding(Severity.ERROR, evidence=("changed",)).fingerprint
    swapped = a.model_copy(update={"locations": ("b", "a")})
    assert swapped.fingerprint == a.model_copy(update={"locations": ("a", "b")}).fingerprint
    assert len(a.fingerprint) == 16
    assert a.model_dump()["fingerprint"] == a.fingerprint
