from __future__ import annotations

from typing import Any

import pytest

from rubricguard.findings import Severity

from helpers import audit_data, rule_ids


def _with_c1(bundle_data: dict[str, Any], text: str, **extra: Any) -> dict[str, Any]:
    bundle_data["rubric"]["criteria"][0].update({"text": text, **extra})
    return bundle_data


def _amb(bundle_data: dict[str, Any]) -> list[Any]:
    return [f for f in audit_data(bundle_data).findings if f.rule_id.startswith("RG-AMB")]


def test_concrete_criteria_are_not_flagged(bundle_data: dict[str, Any]) -> None:
    assert _amb(bundle_data) == []


def test_vague_wording_without_anchor_is_flagged(bundle_data: dict[str, Any]) -> None:
    [finding] = _amb(
        _with_c1(
            bundle_data,
            "Handles uppercase input appropriately",
            points=2,
        )
    )
    assert finding.rule_id == "RG-AMB-001"
    assert finding.evidence == ("appropriately",)


def test_vague_wording_on_a_heavy_criterion_is_an_error(bundle_data: dict[str, Any]) -> None:
    # C1 is 5 of 10 points: at least 25% of the total.
    [finding] = _amb(_with_c1(bundle_data, "Code is clean and well-structured"))
    assert finding.severity is Severity.ERROR
    assert finding.evidence == ("clean", "well-structured")


def test_gating_criterion_counts_as_heavy(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"][0]["points"] = 1
    bundle_data["rubric"]["criteria"][1]["points"] = 9
    [finding] = _amb(_with_c1(bundle_data, "Handles input properly", gating=True))
    assert finding.severity is Severity.ERROR


@pytest.mark.parametrize(
    "extra",
    [
        {"text": "Handles uppercase properly: `ABC` becomes `abc`"},
        {"text": "Handles uppercase properly", "pass_condition": "returns 'abc' for 'ABC'"},
        {
            "text": "Handles uppercase properly",
            "verification": {"method": "automated", "tests": ["t::upper"]},
        },
        {"text": "Handles uppercase properly in slugify()"},
    ],
)
def test_measurable_anchor_resolves_vague_wording(
    bundle_data: dict[str, Any], extra: dict[str, Any]
) -> None:
    assert _amb(_with_c1(bundle_data, **extra)) == []


def test_apostrophes_are_not_mistaken_for_literals(bundle_data: dict[str, Any]) -> None:
    # Regression: "user's ... doesn't" matched as a single-quoted literal, hiding vagueness.
    findings = _amb(_with_c1(bundle_data, "Treats the user's input properly and doesn't crash"))
    assert [f.rule_id for f in findings] == ["RG-AMB-001"]


@pytest.mark.parametrize("text", ["Supports wellness tags", "Prints goodbye", "Is fastidious"])
def test_vague_terms_match_whole_words_only(bundle_data: dict[str, Any], text: str) -> None:
    assert _amb(_with_c1(bundle_data, text)) == []


def test_open_ended_list(bundle_data: dict[str, Any]) -> None:
    findings = _amb(_with_c1(bundle_data, "Accepts separators such as `_`, `.`, etc."))
    assert [f.rule_id for f in findings] == ["RG-AMB-002"]
    assert findings[0].evidence == ("such as", "etc.")


def test_and_or(bundle_data: dict[str, Any]) -> None:
    findings = _amb(_with_c1(bundle_data, "Strips `-` and/or `_` from the ends"))
    assert [f.rule_id for f in findings] == ["RG-AMB-003"]


def test_comparative_needs_a_baseline(bundle_data: dict[str, Any]) -> None:
    assert rule_ids_for(_with_c1(bundle_data, "Produces smaller slugs")) == ["RG-AMB-004"]


def test_comparative_with_baseline_is_fine(bundle_data: dict[str, Any]) -> None:
    assert rule_ids_for(_with_c1(bundle_data, "Produces smaller slugs than the input")) == []


def rule_ids_for(bundle_data: dict[str, Any]) -> list[str]:
    return [r for r in rule_ids(audit_data(bundle_data)) if r.startswith("RG-AMB")]
