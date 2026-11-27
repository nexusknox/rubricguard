from __future__ import annotations

from typing import Any

from rubricguard.findings import Severity, Verdict

from helpers import audit_data, rule_ids


def _crit(cid: str, points: float, **extra: Any) -> dict[str, Any]:
    # Linked to R1 so these structural tests do not also trip alignment rules.
    return {
        "id": cid,
        "text": f"Criterion {cid} returns `x`",
        "points": points,
        "covers": ["R1"],
        **extra,
    }


def test_well_formed_rubric_has_no_structure_findings(bundle_data: dict[str, Any]) -> None:
    report = audit_data(bundle_data)
    assert report.findings == []
    assert report.verdict is Verdict.PASS


def test_dangling_coverage_link(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"][1]["covers"] = ["R2", "R9"]
    report = audit_data(bundle_data)
    [finding] = report.findings
    assert finding.rule_id == "RG-STR-001"
    assert finding.severity is Severity.ERROR
    assert finding.locations == ("criterion:C2",)
    assert "R9" in finding.message
    assert report.verdict is Verdict.FAIL


def test_test_inventory_link_to_unknown_requirement(bundle_data: dict[str, Any]) -> None:
    bundle_data["tests"] = {"inventory": [{"id": "t1", "covers": ["R1", "R7"]}]}
    assert rule_ids(audit_data(bundle_data), "RG-STR") == ["RG-STR-007"]


def test_points_must_sum_to_total(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"][1]["points"] = 4
    report = audit_data(bundle_data)
    # 9 points available and threshold 10: also unpassable, which is reported separately.
    assert rule_ids(report) == ["RG-STR-003", "RG-STR-002"]
    assert report.findings[1].evidence == ("sum(required)=9", "total_points=10")


def test_bonus_and_penalty_points_do_not_count_towards_total(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["rubric"]["criteria"] += [
        _crit("C3", 3, kind="bonus"),
        _crit("C4", 5, kind="penalty"),
    ]
    assert audit_data(bundle_data).findings == []


def test_threshold_reachable_only_with_bonus(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["pass_threshold"] = 12
    bundle_data["rubric"]["criteria"].append(_crit("C3", 3, kind="bonus"))
    assert rule_ids(audit_data(bundle_data)) == ["RG-STR-004"]


def test_unreachable_threshold_is_critical(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["pass_threshold"] = 11
    [finding] = audit_data(bundle_data).findings
    assert (finding.rule_id, finding.severity) == ("RG-STR-003", Severity.CRITICAL)


def test_float_points_are_compared_with_tolerance(bundle_data: dict[str, Any]) -> None:
    rubric = bundle_data["rubric"]
    rubric["total_points"] = 0.3
    rubric["pass_threshold"] = 0.3
    rubric["criteria"][0]["points"] = 0.1
    rubric["criteria"][1]["points"] = 0.2
    assert audit_data(bundle_data).findings == []


def test_zero_point_criterion_only_flagged_when_not_gating(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"].append(_crit("C3", 0))
    assert rule_ids(audit_data(bundle_data)) == ["RG-STR-005"]
    bundle_data["rubric"]["criteria"][-1]["gating"] = True
    assert audit_data(bundle_data).findings == []


def test_reference_outcome_for_unknown_criterion(bundle_data: dict[str, Any]) -> None:
    bundle_data["reference"] = {
        "expected_behaviour": "slug",
        "criterion_outcomes": {"C1": "pass", "C2": "pass", "C_OLD": "pass"},
    }
    [finding] = audit_data(bundle_data).findings
    assert finding.rule_id == "RG-STR-006"
    assert finding.locations == ("reference:C_OLD",)
