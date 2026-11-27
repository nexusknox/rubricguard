from __future__ import annotations

import pytest

from rubricguard.bundle import RequirementLevel, Task
from rubricguard.requirements import classify, resolve_requirements

MUST, SHOULD, MAY = RequirementLevel.MUST, RequirementLevel.SHOULD, RequirementLevel.MAY


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("The endpoint must return 429 when limited.", (MUST, False)),
        ("Responses shall include a Retry-After header.", (MUST, False)),
        ("The client needs to retry idempotent calls.", (MUST, False)),
        ("Passwords must not be logged.", (MUST, True)),
        ("Never store tokens in plain text.", (MUST, True)),
        ("Do not use global state.", (MUST, True)),
        ("It should log rejected requests.", (SHOULD, False)),
        ("It should not block the event loop.", (SHOULD, True)),
        ("You may cache results in memory.", (MAY, False)),
        ("Metrics are optional.", (MAY, False)),
        ("The service exposes a /health route.", None),
    ],
)
def test_classify(statement: str, expected: tuple[RequirementLevel, bool] | None) -> None:
    assert classify(statement) == expected


def test_explicit_requirements_are_used_as_given_with_polarity() -> None:
    task = Task(
        id="T",
        title="t",
        description="Ignored when requirements are listed. It must fly.",
        requirements=[
            {"id": "R1", "text": "Never log secrets"},  # type: ignore[list-item]
            {"id": "R2", "text": "Return JSON", "level": "should"},
        ],
    )
    r1, r2 = resolve_requirements(task)
    assert (r1.id, r1.level, r1.negative, r1.extracted) == ("R1", MUST, True, False)
    assert (r2.id, r2.level, r2.negative) == ("R2", SHOULD, False)


def test_requirements_are_extracted_from_prose_when_not_listed() -> None:
    task = Task(
        id="T",
        title="t",
        description="Implement a token bucket. It must allow 10 requests per second.\n"
        "- It should expose metrics\n- Never sleep in the handler\nGood luck.",
    )
    extracted = resolve_requirements(task)
    assert [(r.id, r.level, r.negative) for r in extracted] == [
        ("X1", MUST, False),
        ("X2", SHOULD, False),
        ("X3", MUST, True),
    ]
    assert all(r.extracted for r in extracted)
    assert extracted[0].text == "It must allow 10 requests per second."
