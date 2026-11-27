from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from pydantic import ValidationError

from rubricguard.bundle import AuditBundle, BundleDocument, CriterionKind, RubricRef
from rubricguard.schemas import SCHEMA_MODELS, render_schema

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"


def test_minimal_bundle_is_valid(bundle_data: dict[str, Any]) -> None:
    bundle = AuditBundle.model_validate(bundle_data)
    assert bundle.rubric.criteria[0].kind is CriterionKind.REQUIRED
    assert bundle.rubric.criterion("C2") is not None
    assert bundle.rubric.criterion("missing") is None


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("task", "requirements", 1, "id"), "R1", "duplicate requirement id"),
        (("rubric", "criteria", 1, "id"), "C1", "duplicate criterion id"),
        (("rubric", "criteria", 0, "id"), "R1", "used for both a requirement and a criterion"),
        (("rubric", "criteria", 0, "points"), -1, "greater than or equal to 0"),
        (("rubric", "criteria", 0, "points"), float("nan"), "finite number"),
        (("rubric", "total_points"), 0, "greater than 0"),
        (("rubric", "criteria", 0, "id"), "has space", "should match pattern"),
        (("rubric", "criteria", 0, "kind"), "mandatory", "'required', 'bonus' or 'penalty'"),
        (("rubric", "criteria"), [], "at least 1 item"),
        (("version",), 2, "Input should be 1"),
    ],
)
def test_malformed_input_is_rejected(
    bundle_data: dict[str, Any], path: tuple[Any, ...], value: Any, message: str
) -> None:
    target: Any = bundle_data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValidationError, match=message):
        AuditBundle.model_validate(bundle_data)


def test_unknown_field_is_rejected_to_catch_typos(bundle_data: dict[str, Any]) -> None:
    criterion = bundle_data["rubric"]["criteria"][0]
    criterion["cover"] = criterion.pop("covers")
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        AuditBundle.model_validate(bundle_data)


def test_duplicate_test_ids_are_rejected(bundle_data: dict[str, Any]) -> None:
    bundle_data["tests"] = {"inventory": [{"id": "t::a"}, {"id": "t::a"}]}
    with pytest.raises(ValidationError, match="duplicate test id"):
        AuditBundle.model_validate(bundle_data)


def test_dangling_references_are_accepted_for_the_rules_to_report(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["rubric"]["criteria"][0]["covers"] = ["R99"]
    bundle_data["reference"] = {"expected_behaviour": "x", "criterion_outcomes": {"C9": "pass"}}
    AuditBundle.model_validate(bundle_data)


def test_models_are_immutable(bundle_data: dict[str, Any]) -> None:
    bundle = AuditBundle.model_validate(bundle_data)
    with pytest.raises(ValidationError, match="frozen"):
        bundle.rubric.criteria[0].points = 100  # type: ignore[misc]


def test_markdown_reference_allowed_only_in_document_form(bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"] = {"markdown": "rubric.md"}
    document = BundleDocument.model_validate(bundle_data)
    assert isinstance(document.rubric, RubricRef)
    with pytest.raises(ValidationError):
        AuditBundle.model_validate(bundle_data)


def test_test_ids_accept_pytest_node_ids(bundle_data: dict[str, Any]) -> None:
    bundle_data["tests"] = {"inventory": [{"id": "tests/test_slug.py::test_spaces[a b]"}]}
    with pytest.raises(ValidationError):  # whitespace inside a node id is not supported
        AuditBundle.model_validate(bundle_data)
    bundle_data["tests"] = {"inventory": [{"id": "tests/test_slug.py::test_spaces"}]}
    AuditBundle.model_validate(bundle_data)


@pytest.mark.parametrize("filename", sorted(SCHEMA_MODELS))
def test_committed_schema_matches_models(filename: str) -> None:
    committed = (SCHEMA_DIR / filename).read_text(encoding="utf-8")
    assert committed == render_schema(SCHEMA_MODELS[filename]), (
        'schema drift: regenerate with rubricguard.schemas.export_schemas(Path("schemas"))'
    )


def test_json_schema_agrees_with_models_on_shape(bundle_data: dict[str, Any]) -> None:
    schema = json.loads((SCHEMA_DIR / "audit-bundle.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(bundle_data, schema)

    bundle_data["rubric"]["criteria"][0]["points"] = -5
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bundle_data, schema)
