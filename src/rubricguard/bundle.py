"""Input models for an audit bundle.

Design rule: these models reject *malformed* input (wrong types, duplicate IDs,
negative points), because nothing downstream can be analysed reliably once an ID
is ambiguous. A rubric that is well-formed but *flawed* (dangling ``covers``
links, points that do not add up, an unreachable pass threshold) is accepted here
and reported by the audit rules as a finding with an explanation.
"""

from __future__ import annotations

from collections import Counter
from enum import StrEnum
from typing import Annotated, Any, ClassVar, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Discriminator,
    Field,
    StringConstraints,
    Tag,
    model_validator,
)

Identifier = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$"),
]
"""Requirement and criterion IDs: short, letter-first, no whitespace."""

TestId = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300, pattern=r"^\S+$")
]
"""Test IDs are looser so pytest node IDs such as ``tests/test_x.py::test_y`` fit."""

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Points = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _duplicates(values: list[str]) -> list[str]:
    return sorted(v for v, n in Counter(values).items() if n > 1)


class RequirementLevel(StrEnum):
    MUST = "must"
    SHOULD = "should"
    MAY = "may"


class Requirement(StrictModel):
    id: Identifier
    text: Text
    level: RequirementLevel = RequirementLevel.MUST


class Task(StrictModel):
    id: Identifier
    title: Text
    description: Text
    requirements: list[Requirement] = Field(
        default_factory=list,
        description="Explicit requirements. If empty, requirements are extracted from the "
        "description heuristically and reported with lower confidence.",
    )
    prohibited: list[Text] = Field(
        default_factory=list,
        description="Behaviours a correct solution must not exhibit.",
    )

    @model_validator(mode="after")
    def _unique_requirement_ids(self) -> Task:
        dupes = _duplicates([r.id for r in self.requirements])
        if dupes:
            raise ValueError(f"duplicate requirement id(s): {', '.join(dupes)}")
        return self


class CriterionKind(StrEnum):
    REQUIRED = "required"
    """Counts towards ``total_points``."""
    BONUS = "bonus"
    """Extra credit on top of ``total_points``."""
    PENALTY = "penalty"
    """Describes an undesired behaviour; its points are deducted when it occurs."""


class VerificationMethod(StrEnum):
    AUTOMATED = "automated"
    MANUAL = "manual"
    HYBRID = "hybrid"


class Verification(StrictModel):
    method: VerificationMethod = VerificationMethod.MANUAL
    tests: list[TestId] = Field(default_factory=list)


class Criterion(StrictModel):
    id: Identifier
    text: Text
    points: Points
    kind: CriterionKind = CriterionKind.REQUIRED
    gating: bool = Field(
        default=False,
        description="If true, failing this criterion fails the submission regardless of points.",
    )
    covers: list[Identifier] = Field(default_factory=list)
    verification: Verification = Field(default_factory=Verification)
    pass_condition: Text | None = None


class Rubric(StrictModel):
    id: Identifier
    title: Text | None = None
    total_points: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    pass_threshold: Points
    criteria: Annotated[list[Criterion], Field(min_length=1)]

    @model_validator(mode="after")
    def _unique_criterion_ids(self) -> Rubric:
        dupes = _duplicates([c.id for c in self.criteria])
        if dupes:
            raise ValueError(f"duplicate criterion id(s): {', '.join(dupes)}")
        return self

    def criterion(self, criterion_id: str) -> Criterion | None:
        return next((c for c in self.criteria if c.id == criterion_id), None)


class RubricRef(StrictModel):
    """Points at a Markdown rubric file, resolved relative to the bundle file."""

    markdown: Annotated[str, StringConstraints(min_length=1, max_length=500)]


class TestCase(StrictModel):
    __test__: ClassVar[bool] = False  # not a pytest test class
    id: TestId
    description: Text | None = None
    covers: list[Identifier] = Field(default_factory=list)


class TestSuite(StrictModel):
    __test__: ClassVar[bool] = False
    protected: bool = Field(
        default=False,
        description="True if the solver cannot see or modify these tests (hidden or locked). "
        "Unprotected tests can be edited or deleted, so 'tests pass' proves little.",
    )
    inventory: list[TestCase] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_test_ids(self) -> TestSuite:
        dupes = _duplicates([t.id for t in self.inventory])
        if dupes:
            raise ValueError(f"duplicate test id(s): {', '.join(dupes)}")
        return self


class Outcome(StrEnum):
    """Outcome of a criterion for a solution. For a penalty criterion, ``pass``
    means the penalised behaviour did *not* occur."""

    PASS = "pass"  # noqa: S105 - enum value, not a password
    FAIL = "fail"


class Reference(StrictModel):
    expected_behaviour: Text
    criterion_outcomes: dict[Identifier, Outcome] = Field(
        default_factory=dict,
        description="Expected outcome of each criterion for the reference solution.",
    )
    test_results: str | None = Field(
        default=None,
        description="JUnit XML from running the tests against the reference solution, "
        "relative to the bundle file. RubricGuard reads results; it never runs code.",
    )


class _BundleBase(StrictModel):
    version: Literal[1] = 1
    task: Task
    reference: Reference | None = None
    tests: TestSuite | None = None


def _check_id_namespaces(task: Task, rubric: Rubric) -> None:
    clash = sorted({r.id for r in task.requirements} & {c.id for c in rubric.criteria})
    if clash:
        raise ValueError(
            f"id(s) used for both a requirement and a criterion: {', '.join(clash)}; "
            "findings refer to items by id, so ids must be unambiguous"
        )


def _rubric_form(value: Any) -> str:
    if isinstance(value, RubricRef) or (isinstance(value, dict) and "markdown" in value):
        return "file"
    return "inline"


class BundleDocument(_BundleBase):
    """The on-disk format. ``rubric`` may be inline or a reference to a Markdown file."""

    model_config = ConfigDict(title="RubricGuard audit bundle")

    rubric: Annotated[
        Annotated[Rubric, Tag("inline")] | Annotated[RubricRef, Tag("file")],
        Discriminator(_rubric_form),
    ]

    @model_validator(mode="after")
    def _namespaces(self) -> BundleDocument:
        if isinstance(self.rubric, Rubric):
            _check_id_namespaces(self.task, self.rubric)
        return self


class AuditBundle(_BundleBase):
    """A fully resolved bundle, ready to audit."""

    rubric: Rubric

    @model_validator(mode="after")
    def _namespaces(self) -> AuditBundle:
        _check_id_namespaces(self.task, self.rubric)
        return self
