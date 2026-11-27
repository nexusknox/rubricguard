from __future__ import annotations

from typing import Any

from rubricguard.findings import Confidence, Severity

from helpers import audit_data, rule_ids


def _only(report: Any, rule_id: str) -> Any:
    matches = [f for f in report.findings if f.rule_id == rule_id]
    assert len(matches) == 1, rule_ids(report)
    return matches[0]


def test_fully_linked_rubric_has_complete_coverage(bundle_data: dict[str, Any]) -> None:
    report = audit_data(bundle_data)
    assert report.findings == []
    assert [(r.requirement_id, r.explicit) for r in report.coverage] == [
        ("R1", ["C1"]),
        ("R2", ["C2"]),
    ]


def test_uncovered_must_is_an_error_with_high_confidence_when_fully_linked(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["task"]["requirements"].append({"id": "R3", "text": "Strip punctuation"})
    finding = _only(audit_data(bundle_data), "RG-ALN-001")
    assert (finding.severity, finding.confidence) == (Severity.ERROR, Confidence.HIGH)
    assert finding.locations == ("requirement:R3",)


def test_uncovered_must_has_medium_confidence_when_links_are_incomplete(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["task"]["requirements"].append({"id": "R3", "text": "Strip punctuation"})
    bundle_data["rubric"]["criteria"][0]["covers"] = []  # C1 now unlinked
    report = audit_data(bundle_data)
    by_requirement = {f.locations[0]: f for f in report.findings if f.rule_id == "RG-ALN-001"}
    # R1 is now uncovered too: C1's wording ("Returns `a-b` for `A B`") cannot be inferred.
    assert sorted(by_requirement) == ["requirement:R1", "requirement:R3"]
    assert by_requirement["requirement:R3"].confidence is Confidence.MEDIUM


def test_should_is_a_warning_and_may_is_not_reported(bundle_data: dict[str, Any]) -> None:
    bundle_data["task"]["requirements"] += [
        {"id": "R3", "text": "Collapse repeated hyphens", "level": "should"},
        {"id": "R4", "text": "Transliterate accents", "level": "may"},
    ]
    report = audit_data(bundle_data)
    assert rule_ids(report) == ["RG-ALN-002"]
    assert report.findings[0].severity is Severity.WARNING


def test_wording_inference_and_its_limits(bundle_data: dict[str, Any]) -> None:
    rubric = bundle_data["rubric"]
    rubric["criteria"][0] = {"id": "C1", "text": "Lowercases every title", "points": 5}
    report = audit_data(bundle_data)
    assert report.coverage[0].inferred == ["C1"]
    assert rule_ids(report, "RG-ALN") == ["RG-ALN-004"]  # covered, but only by inference

    # A criterion with explicit links is never inferred to cover anything else.
    rubric["criteria"][0]["covers"] = ["R2"]
    report = audit_data(bundle_data)
    assert report.coverage[0].inferred == []
    assert "RG-ALN-001" in rule_ids(report)


def test_orphan_criteria(bundle_data: dict[str, Any]) -> None:
    criteria = bundle_data["rubric"]["criteria"]
    criteria.append(
        {"id": "C3", "text": "Includes a haiku about slugs", "points": 2, "kind": "bonus"}
    )
    finding = _only(audit_data(bundle_data), "RG-ALN-003")
    assert finding.severity is Severity.INFO  # bonus orphans are informational

    criteria[-1]["kind"] = "required"
    bundle_data["rubric"]["total_points"] = 12
    assert _only(audit_data(bundle_data), "RG-ALN-003").severity is Severity.WARNING


def test_penalty_for_a_prohibited_behaviour_is_not_an_orphan(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["task"]["prohibited"] = ["Mutating the caller's input string"]
    bundle_data["rubric"]["criteria"].append(
        {"id": "P1", "text": "Mutates the caller's input string", "points": 5, "kind": "penalty"}
    )
    assert audit_data(bundle_data).findings == []


def test_requirements_are_extracted_when_not_listed(bundle_data: dict[str, Any]) -> None:
    task = bundle_data["task"]
    task["requirements"] = []
    task["description"] = "The slug must be lowercase. It should trim surrounding whitespace."
    bundle_data["rubric"]["criteria"] = [
        {"id": "C1", "text": "Slug is lowercase for mixed-case input", "points": 10}
    ]
    report = audit_data(bundle_data)
    assert [(r.requirement_id, r.source, r.inferred) for r in report.coverage] == [
        ("X1", "extracted", ["C1"]),
        ("X2", "extracted", []),
    ]
    uncovered = _only(report, "RG-ALN-002")
    assert (uncovered.severity, uncovered.confidence) == (Severity.INFO, Confidence.MEDIUM)
    assert "RG-ALN-005" not in rule_ids(report)


def test_description_requirement_missing_from_list(bundle_data: dict[str, Any]) -> None:
    bundle_data["task"]["description"] += " Slugs must never exceed 80 characters."
    finding = _only(audit_data(bundle_data), "RG-ALN-005")
    assert finding.evidence == ("Slugs must never exceed 80 characters.",)

    bundle_data["task"]["prohibited"] = ["Slugs exceeding 80 characters"]
    assert "RG-ALN-005" not in rule_ids(audit_data(bundle_data))


def test_optional_work_outweighing_mandatory_work(bundle_data: dict[str, Any]) -> None:
    bundle_data["task"]["requirements"].append(
        {"id": "R3", "text": "Collapse repeated hyphens", "level": "should"}
    )
    rubric = bundle_data["rubric"]
    rubric["criteria"].append(
        {"id": "C3", "text": "`a--b` becomes `a-b`", "points": 5, "covers": ["R3"]}
    )
    rubric["total_points"] = rubric["pass_threshold"] = 15
    assert "RG-ALN-006" not in rule_ids(audit_data(bundle_data))  # 5 is not more than 5

    rubric["criteria"][-1]["points"] = 8
    rubric["total_points"] = rubric["pass_threshold"] = 18
    finding = _only(audit_data(bundle_data), "RG-ALN-006")
    assert finding.evidence == ("C3=8", "C1=5")
