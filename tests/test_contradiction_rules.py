from __future__ import annotations

from typing import Any

from rubricguard.findings import Confidence, Finding, Severity

from helpers import audit_data


def _bundle(
    requirements: list[tuple[str, str]],
    criteria: list[dict[str, Any]],
    prohibited: list[str] | None = None,
) -> dict[str, Any]:
    total = sum(c["points"] for c in criteria if c.get("kind", "required") == "required")
    return {
        "task": {
            "id": "T",
            "title": "t",
            "description": "See requirements.",
            "requirements": [{"id": i, "text": t} for i, t in requirements],
            "prohibited": prohibited or [],
        },
        "rubric": {
            "id": "RB",
            "total_points": total,
            "pass_threshold": total,
            "criteria": criteria,
        },
    }


def _crit(cid: str, text: str, points: float = 5, **extra: Any) -> dict[str, Any]:
    return {"id": cid, "text": text, "points": points, "covers": ["R1"], **extra}


def _con(data: dict[str, Any]) -> list[Finding]:
    return [f for f in audit_data(data).findings if f.rule_id.startswith("RG-CON")]


def test_criteria_with_incompatible_limits() -> None:
    [finding] = _con(
        _bundle(
            [("R1", "Serve cached reads")],
            [
                _crit("C1", "Response time is within 200 ms"),
                _crit("C2", "Response time is at least 0.5 s"),
            ],
        )
    )
    assert finding.rule_id == "RG-CON-001"
    assert finding.locations == ("criterion:C1", "criterion:C2")
    assert "<= 200 ms" in finding.message
    assert ">= 500 ms" in finding.message


def test_criterion_limit_conflicting_with_task() -> None:
    [finding] = _con(
        _bundle(
            [("R1", "Uploads must be at most 5 MB")],
            [_crit("C1", "Accepts uploads of at least 10 MB")],
        )
    )
    assert (finding.rule_id, finding.severity) == ("RG-CON-002", Severity.ERROR)


def test_compatible_or_unrelated_limits_are_not_flagged() -> None:
    assert (
        _con(
            _bundle(
                [("R1", "Responses must arrive within 2 s")],
                [
                    _crit("C1", "Response time is within 200 ms"),  # tighter, compatible
                    _crit("C2", "Timeout is at least 30 s"),  # different subject
                    _crit("C3", "Response payload is at most 1 MB"),  # different dimension
                    _crit("C4", "Response time is more than 200 ms", kind="penalty"),
                ],  # agrees with C1
            )
        )
        == []
    )


def test_criterion_rewarding_a_prohibited_behaviour() -> None:
    [finding] = _con(
        _bundle(
            [("R1", "Authenticate users")],
            [_crit("C1", "Logs the raw password for debugging")],
            prohibited=["Logging the raw password"],
        )
    )
    assert finding.rule_id == "RG-CON-004"
    assert (finding.severity, finding.confidence) == (Severity.ERROR, Confidence.MEDIUM)


def test_antonyms_are_recognised_as_opposites() -> None:
    [finding] = _con(
        _bundle(
            [("R1", "Reject rows with negative amounts")],
            [_crit("C1", "Accepts rows with negative amounts as credit notes")],
        )
    )
    assert finding.rule_id == "RG-CON-004"
    assert finding.locations == ("requirement:R1", "criterion:C1")


def test_penalty_that_mirrors_a_reward_is_a_contradiction() -> None:
    findings = _con(
        _bundle(
            [("R1", "Cache responses")],
            [
                _crit("C1", "Caches responses in memory"),
                _crit("C2", "Caches responses in memory", kind="penalty"),
            ],
        )
    )
    # C2 contradicts C1 and also penalises what R1 asks for.
    assert {(f.rule_id, f.locations) for f in findings} == {
        ("RG-CON-003", ("criterion:C1", "criterion:C2")),
        ("RG-CON-004", ("requirement:R1", "criterion:C2")),
    }


def test_consistent_penalties_and_differing_numbers_are_not_flagged() -> None:
    assert (
        _con(
            _bundle(
                [("R1", "Return 400 for invalid JSON input")],
                [
                    _crit("C1", "Returns 400 for invalid JSON input"),
                    _crit("C2", "Returns 500 for invalid JSON input", kind="penalty"),
                    _crit("C3", "Logs the raw password", kind="penalty"),
                ],
                prohibited=["Logging the raw password"],
            )
        )
        == []
    )


def test_partial_overlap_is_a_low_confidence_warning() -> None:
    [finding] = _con(
        _bundle(
            # 4 of 5 terms shared, neither set contains the other: a weak match.
            [("R1", "Retry failed upload requests with backoff")],
            [_crit("C1", "Never retries failed upload requests using jitter")],
        )
    )
    assert (finding.severity, finding.confidence) == (Severity.WARNING, Confidence.LOW)


def test_task_that_contradicts_itself() -> None:
    [finding] = _con(
        _bundle(
            [("R1", "Accept negative amounts")],
            [_crit("C1", "Imports the sample file without errors")],
            prohibited=["Accepting negative amounts"],
        )
    )
    assert (finding.rule_id, finding.severity) == ("RG-CON-005", Severity.WARNING)
