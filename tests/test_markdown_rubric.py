from __future__ import annotations

import pytest

from rubricguard.bundle import CriterionKind, VerificationMethod
from rubricguard.errors import InputError
from rubricguard.markdown_rubric import parse_markdown_rubric

VALID = """\
# Rate limiter rubric
id: RL-RUBRIC
total_points: 100
pass_threshold: 70

## Criteria
- C1 (60 pts; covers R1, R2; tests tests/test_rl.py::test_burst; gating): Rejects the 11th call
  - pass if: the 11th request inside one window returns HTTP 429
- C2 (40 pts; covers R3; manual): Explains the algorithm choice in the README
- C3 (5 pts; bonus): Exposes metrics
- C4 (10 pts; penalty; covers R1): Sleeps inside the request handler
"""


def test_parses_all_attributes() -> None:
    rubric = parse_markdown_rubric(VALID)
    assert rubric.id == "RL-RUBRIC"
    assert rubric.title == "Rate limiter rubric"
    assert (rubric.total_points, rubric.pass_threshold) == (100, 70)
    c1, c2, c3, c4 = rubric.criteria
    assert c1.covers == ["R1", "R2"]
    assert c1.gating is True
    assert c1.verification.method is VerificationMethod.AUTOMATED
    assert c1.verification.tests == ["tests/test_rl.py::test_burst"]
    assert c1.pass_condition == "the 11th request inside one window returns HTTP 429"
    assert c2.verification.method is VerificationMethod.MANUAL
    assert c3.kind is CriterionKind.BONUS
    assert c4.kind is CriterionKind.PENALTY
    assert c4.gating is False


def _problems(text: str) -> list[str]:
    with pytest.raises(InputError) as info:
        parse_markdown_rubric(text, source="r.md")
    return info.value.problems


def test_reports_every_problem_with_line_numbers() -> None:
    problems = _problems(
        "id: X\n"
        "total_points: 10\n"
        "- C1 (ten points): Text\n"
        "- C2 (5 pts; cover R1): Text\n"
        "Some stray prose that would otherwise be ignored\n"
    )
    assert problems == [
        "line 3: first attribute must be the points, e.g. '10 pts'",
        "line 4: unknown attribute 'cover R1'",
        "line 5: unrecognised line: 'Some stray prose that would otherwise be ignored'",
        "missing header 'pass_threshold'",
    ]


def test_pass_if_must_follow_a_criterion_and_be_unique() -> None:
    problems = _problems(
        "id: X\ntotal_points: 10\npass_threshold: 5\n"
        "  - pass if: orphan\n"
        "- C1 (10 pts): Text\n"
        "  - pass if: one\n"
        "  - pass if: two\n"
    )
    assert problems == [
        "line 4: 'pass if' must follow a criterion",
        "line 7: criterion already has a pass condition",
    ]


def test_headers_after_criteria_and_duplicates_are_rejected() -> None:
    problems = _problems(
        "id: X\nid: Y\ntotal_points: 10\npass_threshold: 5\n- C1 (10 pts): T\ntotal_points: 20\n"
    )
    assert problems == [
        "line 2: duplicate header 'id'",
        "line 6: header 'total_points' must precede criteria",
    ]


def test_model_errors_are_mapped_back_to_lines() -> None:
    problems = _problems(
        "id: X\ntotal_points: 10\npass_threshold: 5\n- C1 (10 pts): ok\n- C1 (5 pts): dup\n"
        "- bad id (1 pts): x\n"
    )
    # "bad id" fails the line grammar first (ids cannot contain spaces).
    assert problems == ["line 6: unrecognised line: '- bad id (1 pts): x'"]

    problems = _problems("id: X\ntotal_points: 10\npass_threshold: 5\n- 9C (10 pts): ok\n")
    assert problems[0].startswith("line 4: id: String should match pattern")


def test_duplicate_criterion_ids_are_rejected() -> None:
    problems = _problems(
        "id: X\ntotal_points: 10\npass_threshold: 5\n- C1 (5 pts): a\n- C1 (5 pts): b\n"
    )
    assert problems == ["rubric: Value error, duplicate criterion id(s): C1"]
