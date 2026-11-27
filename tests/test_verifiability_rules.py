from __future__ import annotations

from typing import Any

import pytest

from rubricguard.bundle import AuditBundle
from rubricguard.engine import audit
from rubricguard.findings import AuditReport, Severity
from rubricguard.junit import parse_junit
from rubricguard.verifiability import Verifiability

from helpers import rule_ids


def _run(data: dict[str, Any], junit: str | None = None) -> AuditReport:
    results = parse_junit(junit) if junit is not None else None
    return audit(AuditBundle.model_validate(data), results)


def _automate(data: dict[str, Any], cid_index: int, *tests: str, method: str = "automated") -> None:
    data["rubric"]["criteria"][cid_index]["verification"] = {"method": method, "tests": list(tests)}


@pytest.fixture
def tested(bundle_data: dict[str, Any]) -> dict[str, Any]:
    """Both criteria backed by tests that exist in the inventory."""
    bundle_data["tests"] = {
        "protected": True,
        "inventory": [{"id": "t::lower"}, {"id": "t::spaces"}],
    }
    _automate(bundle_data, 0, "t::lower")
    _automate(bundle_data, 1, "t::spaces")
    return bundle_data


def test_profiles_classify_each_criterion(tested: dict[str, Any]) -> None:
    tested["rubric"]["criteria"].append(
        {"id": "C3", "text": "Docs read nicely", "points": 1, "kind": "bonus", "covers": ["R1"]}
    )
    report = _run(tested)
    assert [(p.criterion_id, p.verifiability) for p in report.criteria] == [
        ("C1", Verifiability.AUTOMATED),
        ("C2", Verifiability.AUTOMATED),
        ("C3", Verifiability.JUDGMENT),
    ]
    assert rule_ids(report, "RG-VER") == []


def test_checkable_without_tests(bundle_data: dict[str, Any]) -> None:
    report = _run(bundle_data)
    assert {p.verifiability for p in report.criteria} == {Verifiability.CHECKABLE}
    assert report.criteria[0].anchors == ["`a-b`", "`A B`"]


def test_automated_without_tests(bundle_data: dict[str, Any]) -> None:
    _automate(bundle_data, 0)
    report = _run(bundle_data)
    assert rule_ids(report, "RG-VER") == ["RG-VER-001"]
    assert report.criteria[0].verifiability is Verifiability.CHECKABLE  # falls back


def test_unknown_test_and_unused_test(tested: dict[str, Any]) -> None:
    _automate(tested, 1, "t::renamed")
    report = _run(tested)
    assert rule_ids(report, "RG-VER") == ["RG-VER-002", "RG-VER-009"]
    assert report.findings[0].evidence == ("t::renamed",)
    assert report.criteria[1].verifiability is not Verifiability.AUTOMATED


def test_tests_without_inventory_are_noted_once(bundle_data: dict[str, Any]) -> None:
    _automate(bundle_data, 0, "t::a")
    _automate(bundle_data, 1, "t::b", method="hybrid")
    report = _run(bundle_data)
    assert rule_ids(report, "RG-VER") == ["RG-VER-003"]
    assert report.findings[0].locations == ("criterion:C1", "criterion:C2")


def test_manual_method_with_tests(bundle_data: dict[str, Any]) -> None:
    _automate(bundle_data, 0, "t::a", method="manual")
    bundle_data["tests"] = {"inventory": [{"id": "t::a"}]}
    assert rule_ids(_run(bundle_data), "RG-VER") == ["RG-VER-006"]


def test_heavy_judgment_and_judgment_share(bundle_data: dict[str, Any]) -> None:
    criteria = bundle_data["rubric"]["criteria"]
    criteria[0]["text"] = "Handles titles sensibly"
    criteria[1]["text"] = "Output looks tidy"
    report = _run(bundle_data)
    assert rule_ids(report, "RG-VER") == ["RG-VER-004", "RG-VER-004", "RG-VER-005"]
    [share] = [f for f in report.findings if f.rule_id == "RG-VER-005"]
    assert share.severity is Severity.WARNING
    assert share.evidence == ("judgment_points=10", "total_points=10")


def test_light_judgment_is_tolerated(bundle_data: dict[str, Any]) -> None:
    criteria = bundle_data["rubric"]["criteria"]
    criteria[0]["points"] = 9
    criteria[1].update(points=1, text="Output looks tidy")
    assert rule_ids(_run(bundle_data), "RG-VER") == []  # 1 of 10 points, not heavy


JUNIT = """<testsuite>
  <testcase classname="t" name="lower"/>
  <testcase classname="t" name="spaces"><skipped/></testcase>
</testsuite>"""


def test_reference_results_evidence(tested: dict[str, Any]) -> None:
    report = _run(tested, JUNIT)
    assert rule_ids(report, "RG-VER") == ["RG-VER-008"]

    _automate(tested, 0, "t::lower", "t::not_run")
    tested["tests"]["inventory"].append({"id": "t::not_run"})
    report = _run(tested, JUNIT)
    assert rule_ids(report, "RG-VER") == ["RG-VER-007", "RG-VER-008"]
