from __future__ import annotations

from typing import Any

import pytest

from rubricguard.bundle import AuditBundle
from rubricguard.engine import audit
from rubricguard.findings import AuditReport, Finding, Severity
from rubricguard.junit import parse_junit

from helpers import rule_ids


def _run(data: dict[str, Any], junit: str | None = None) -> AuditReport:
    return audit(AuditBundle.model_validate(data), parse_junit(junit) if junit else None)


def _only(report: AuditReport, rule_id: str) -> Finding:
    [finding] = [f for f in report.findings if f.rule_id == rule_id]
    return finding


def _intervals(threshold: float = 60, *, gate_behaviour: bool = False) -> dict[str, Any]:
    req = ["R1"]
    return {
        "task": {
            "id": "T",
            "title": "Merge intervals",
            "description": "Write merge_intervals(intervals) returning merged ranges.",
            "requirements": [{"id": "R1", "text": "Merge overlapping intervals"}],
        },
        "rubric": {
            "id": "RB",
            "total_points": 100,
            "pass_threshold": threshold,
            "criteria": [
                {"id": "C1", "text": "Code compiles without errors", "points": 30, "covers": req},
                {
                    "id": "C2",
                    "text": "Function `merge_intervals` is defined",
                    "points": 20,
                    "covers": req,
                },
                {"id": "C3", "text": "Includes docstrings", "points": 10, "covers": req},
                {
                    "id": "C4",
                    "text": "Returns `[[1,4]]` for `[[1,3],[2,4]]`",
                    "points": 40,
                    "covers": req,
                    "gating": gate_behaviour,
                },
            ],
        },
    }


def test_superficial_solution_can_pass() -> None:
    report = _run(_intervals())
    finding = _only(report, "RG-FPR-001")
    assert finding.severity is Severity.CRITICAL
    assert finding.locations == ("criterion:C1", "criterion:C2", "criterion:C3")
    assert "worth 60 pts" in finding.message
    assert [p.superficial for p in report.criteria] == [True, True, True, False]


def test_gating_behaviour_check_blocks_superficial_pass() -> None:
    report = _run(_intervals(gate_behaviour=True))
    assert "RG-FPR-001" not in rule_ids(report)
    assert "blocked by gating C4" in _only(report, "RG-FPR-002").message


def test_large_superficial_share_below_threshold() -> None:
    report = _run(_intervals(threshold=70))
    # Every criterion covers R1, so failing R1 forfeits all points: RG-FPR-005 stays quiet.
    assert rule_ids(report, "RG-FPR") == ["RG-FPR-002"]


def test_behavioural_detail_rescues_a_surface_phrase(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"][0]["text"] = "Runs without errors and returns `a-b`"
    assert _run(bundle_data).criteria[0].superficial is False


def test_tests_pass_with_editable_tests(bundle_data: dict[str, Any]) -> None:
    c1 = bundle_data["rubric"]["criteria"][0]
    c1.update(text="All tests pass", verification={"method": "automated", "tests": ["t::a"]})
    bundle_data["tests"] = {"inventory": [{"id": "t::a"}]}
    report = _run(bundle_data)
    assert _only(report, "RG-FPR-003").severity is Severity.ERROR
    assert report.criteria[0].superficial is True

    bundle_data["tests"]["protected"] = True
    report = _run(bundle_data)
    assert rule_ids(report, "RG-FPR") == []
    assert report.criteria[0].superficial is False


def test_prohibition_without_a_penalty(bundle_data: dict[str, Any]) -> None:
    bundle_data["task"]["prohibited"] = ["Logging the raw title"]
    assert _only(_run(bundle_data), "RG-FPR-004").evidence == ("Logging the raw title",)

    bundle_data["rubric"]["criteria"].append(
        {"id": "P1", "text": "Logs the raw title", "points": 5, "kind": "penalty"}
    )
    assert "RG-FPR-004" not in rule_ids(_run(bundle_data))


def test_rewarding_criterion_with_shared_nouns_does_not_enforce_a_prohibition(
    bundle_data: dict[str, Any],
) -> None:
    # Regression: a criterion rewarding "a registered address receives an email" was
    # counted as enforcing "do not reveal whether an email address is registered".
    bundle_data["task"]["prohibited"] = ["Revealing whether an email address is registered"]
    bundle_data["rubric"]["criteria"][0]["text"] = (
        "A registered address receives an email containing `a-b`"
    )
    assert "RG-FPR-004" in rule_ids(_run(bundle_data))

    bundle_data["rubric"]["criteria"][0]["text"] = (
        "Never reveals whether an email address is registered; returns `a-b`"
    )
    assert "RG-FPR-004" not in rule_ids(_run(bundle_data))


def _four_musts(threshold: float) -> dict[str, Any]:
    reqs = [{"id": f"R{i}", "text": f"Requirement number {i}"} for i in range(1, 5)]
    crits = [
        {"id": f"C{i}", "text": f"Returns `{i}`", "points": 25, "covers": [f"R{i}"]}
        for i in range(1, 5)
    ]
    return {
        "task": {"id": "T", "title": "t", "description": "d", "requirements": reqs},
        "rubric": {"id": "RB", "total_points": 100, "pass_threshold": threshold, "criteria": crits},
    }


def test_mandatory_requirements_that_can_be_failed_while_passing() -> None:
    data = _four_musts(threshold=70)
    finding = _only(_run(data), "RG-FPR-005")
    assert finding.locations == tuple(f"requirement:R{i}" for i in range(1, 5))
    assert finding.evidence[0] == "R1: 75 pts still available"

    data["rubric"]["criteria"][0]["gating"] = True
    assert len(_only(_run(data), "RG-FPR-005").locations) == 3

    assert "RG-FPR-005" not in rule_ids(_run(_four_musts(threshold=80)))


def test_zero_threshold(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["pass_threshold"] = 0
    report = _run(bundle_data)
    assert rule_ids(report, "RG-FPR") == ["RG-FPR-006"]
    assert report.findings[0].severity is Severity.CRITICAL


def _reference(data: dict[str, Any], **outcomes: str) -> dict[str, Any]:
    data["reference"] = {"expected_behaviour": "slugs", "criterion_outcomes": outcomes}
    return data


def test_reference_failing_a_required_criterion(bundle_data: dict[str, Any]) -> None:
    report = _run(_reference(bundle_data, C1="fail", C2="pass"))
    assert _only(report, "RG-FNR-001").locations == ("criterion:C1",)
    unpassable = _only(report, "RG-FNR-002")
    assert "at most 5 of the 10 needed" in unpassable.message


def test_reference_need_not_earn_bonus_points(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"].append(
        {"id": "B1", "text": "Returns `x` fast", "points": 2, "kind": "bonus", "covers": ["R1"]}
    )
    assert rule_ids(_run(_reference(bundle_data, B1="fail")), "RG-FNR") == []


def test_reference_triggering_a_penalty(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"].append(
        {"id": "P1", "text": "Returns `None`", "points": 1, "kind": "penalty", "covers": ["R1"]}
    )
    report = _run(_reference(bundle_data, P1="fail"))
    assert "triggers the penalty P1" in _only(report, "RG-FNR-001").message
    assert "at most 9 of the 10" in _only(report, "RG-FNR-002").message


def test_reference_failing_a_gating_criterion_via_junit(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["pass_threshold"] = 5
    c1 = bundle_data["rubric"]["criteria"][0]
    c1.update(gating=True, verification={"method": "automated", "tests": ["t::lower"]})
    bundle_data["tests"] = {"protected": True, "inventory": [{"id": "t::lower"}]}
    junit = '<testsuite><testcase classname="t" name="lower"><failure/></testcase></testsuite>'
    report = _run(bundle_data, junit)
    assert _only(report, "RG-FNR-001").evidence == ("t::lower: failed",)
    assert "fails gating criteria C1" in _only(report, "RG-FNR-002").message


def test_passing_reference_is_quiet(bundle_data: dict[str, Any]) -> None:
    assert rule_ids(_run(_reference(bundle_data, C1="pass", C2="pass")), "RG-FNR") == []


@pytest.mark.parametrize(
    ("text", "flagged"),
    [
        ("Uses a for loop to build the slug", True),
        ("Uses recursion", True),
        ("Helper named `_norm` exists", True),
        ("Implemented in a single function", True),
        ("Uses the `unidecode` library", True),
        ("Function named `slugify` returns `a-b`", False),  # the task names slugify
        ("Returns `a-b` for `A B`", False),
    ],
)
def test_implementation_detail(bundle_data: dict[str, Any], text: str, flagged: bool) -> None:
    bundle_data["rubric"]["criteria"][0]["text"] = text
    assert ("RG-FNR-003" in rule_ids(_run(bundle_data))) is flagged


def test_implementation_detail_on_gating_criterion_is_an_error(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["rubric"]["criteria"][0].update(text="Uses recursion", gating=True)
    assert _only(_run(bundle_data), "RG-FNR-003").severity is Severity.ERROR


@pytest.mark.parametrize(
    ("text", "description_extra", "flagged"),
    [
        ("Error message is exactly `Invalid title`", "", True),
        (
            "Error message is exactly `Invalid title`",
            " On empty input raise `Invalid title`.",
            False,
        ),
        ("Prints exactly the expected message", "", True),
        ("Retries exactly 3 times", "", False),
    ],
)
def test_exact_wording(
    bundle_data: dict[str, Any], text: str, description_extra: str, flagged: bool
) -> None:
    bundle_data["rubric"]["criteria"][0]["text"] = text
    bundle_data["task"]["description"] += description_extra
    assert ("RG-FNR-004" in rule_ids(_run(bundle_data))) is flagged


def test_optional_requirement_assessed_as_required(bundle_data: dict[str, Any]) -> None:
    bundle_data["task"]["requirements"].append(
        {"id": "R3", "text": "Transliterate accents", "level": "may"}
    )
    rubric = bundle_data["rubric"]
    rubric["criteria"].append(
        {"id": "C3", "text": "`é` becomes `e`", "points": 2, "covers": ["R3"]}
    )
    rubric["total_points"] = 12
    assert _only(_run(bundle_data), "RG-FNR-005").severity is Severity.WARNING

    rubric["criteria"][-1]["kind"] = "bonus"
    rubric["total_points"] = 10
    assert "RG-FNR-005" not in rule_ids(_run(bundle_data))
