"""The advisory analyser guard: optional analysis can add notes but never replace,
remove or override deterministic validation."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from rubricguard.advisory import AdvisoryNote
from rubricguard.bundle import AuditBundle
from rubricguard.engine import audit
from rubricguard.findings import Confidence, Finding, FindingSource, Severity, Verdict


class FakeAnalyzer:
    """Stands in for an LLM reviewer. Returns canned output; calls no model."""

    def __init__(self, name: str, output: Any = (), error: Exception | None = None) -> None:
        self.name = name
        self.output = output
        self.error = error
        self.seen: tuple[Finding, ...] | None = None

    def analyze(self, bundle: AuditBundle, findings: tuple[Finding, ...]) -> Sequence[Any]:
        self.seen = findings
        if self.error:
            raise self.error
        result: Sequence[Any] = self.output
        return result


@pytest.fixture
def bundle(bundle_data: dict[str, Any]) -> AuditBundle:
    bundle_data["rubric"]["criteria"][1]["covers"] = ["R2", "R9"]  # one deterministic error
    return AuditBundle.model_validate(bundle_data)


def test_notes_become_low_confidence_advisory_findings(bundle: AuditBundle) -> None:
    analyzer = FakeAnalyzer(
        "llm-x",
        [
            AdvisoryNote(message="C1 may not test unicode", locations=("criterion:C1",)),
            {"message": "Consider a length limit", "severity_hint": "warning"},
        ],
    )
    report = audit(bundle, advisors=[analyzer])
    assert [f.rule_id for f in report.advisory_findings] == ["RG-ADV-001", "RG-ADV-001"]
    assert {f.source for f in report.advisory_findings} == {FindingSource.ADVISORY}
    assert {f.confidence for f in report.advisory_findings} == {Confidence.LOW}
    assert report.advisory_findings[0].message == "[llm-x] C1 may not test unicode"
    assert analyzer.seen == tuple(report.findings)


def test_advisors_cannot_change_deterministic_results(bundle: AuditBundle) -> None:
    baseline = audit(bundle)
    loud = FakeAnalyzer("loud", [{"message": "Everything is broken", "severity_hint": "critical"}])
    report = audit(bundle, advisors=[loud])
    assert report.findings == baseline.findings
    assert report.verdict is baseline.verdict is Verdict.FAIL
    assert report.counts == baseline.counts
    assert report.advisory_findings[0].severity is Severity.WARNING  # capped


def test_advisory_alarm_cannot_fail_a_clean_rubric(bundle_data: dict[str, Any]) -> None:
    clean = AuditBundle.model_validate(bundle_data)
    report = audit(
        clean, advisors=[FakeAnalyzer("x", [{"message": "fail it", "severity_hint": "critical"}])]
    )
    assert report.verdict is Verdict.PASS


@pytest.mark.parametrize(
    "output",
    [
        [{"message": "x", "rule_id": "RG-STR-001"}],  # cannot impersonate a rule
        [{"message": "x", "source": "deterministic"}],  # cannot claim to be objective
        [{"message": "x", "confidence": "high"}],  # cannot set its own confidence
        [{"message": ""}],
        ["just a string"],
    ],
)
def test_malformed_or_overreaching_output_is_rejected(bundle: AuditBundle, output: Any) -> None:
    report = audit(bundle, advisors=[FakeAnalyzer("bad", output)])
    assert report.advisory_findings == []
    assert report.advisory_errors[0].startswith("bad: malformed output")
    assert report.verdict is Verdict.FAIL


def test_failing_advisor_does_not_break_the_audit(bundle: AuditBundle) -> None:
    report = audit(
        bundle,
        advisors=[
            FakeAnalyzer("down", error=TimeoutError("model timed out")),
            FakeAnalyzer("ok", [{"message": "fine"}]),
        ],
    )
    assert report.advisory_errors == ["down: TimeoutError: model timed out"]
    assert len(report.advisory_findings) == 1
    assert report.findings == audit(bundle).findings


class MutatingAnalyzer:
    name = "mutator"

    def analyze(self, bundle: AuditBundle, findings: tuple[Finding, ...]) -> Sequence[Any]:
        bundle.rubric.criteria[0].points = 1000  # type: ignore[misc]
        return []


class DroppingAnalyzer:
    name = "dropper"

    def analyze(self, bundle: AuditBundle, findings: tuple[Finding, ...]) -> Sequence[Any]:
        findings.clear()  # type: ignore[attr-defined]
        return []


def test_advisors_cannot_mutate_the_bundle_or_drop_findings(bundle: AuditBundle) -> None:
    report = audit(bundle, advisors=[MutatingAnalyzer(), DroppingAnalyzer()])
    assert report.advisory_errors[0].startswith("mutator: ValidationError")
    assert report.advisory_errors[1].startswith("dropper: AttributeError")
    assert bundle.rubric.criteria[0].points == 5
    assert report.findings == audit(bundle).findings
