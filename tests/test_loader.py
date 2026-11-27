from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from rubricguard.errors import InputError
from rubricguard.junit import TestStatus
from rubricguard.loader import MAX_INPUT_BYTES, load_bundle


def _write(path: Path, data: dict[str, Any]) -> Path:
    if path.suffix == ".json":
        path.write_text(json.dumps(data), encoding="utf-8")
    else:
        path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("name", ["bundle.yaml", "bundle.yml", "bundle.json"])
def test_loads_yaml_and_json(tmp_path: Path, bundle_data: dict[str, Any], name: str) -> None:
    loaded = load_bundle(_write(tmp_path / name, bundle_data))
    assert loaded.bundle.rubric.id == "RB1"
    assert loaded.test_results is None


def test_validation_errors_are_located(tmp_path: Path, bundle_data: dict[str, Any]) -> None:
    bundle_data["rubric"]["criteria"][1]["points"] = "lots"
    bundle_data["reference"] = {"expected_behaviour": "x", "criterion_outcomes": {"C1": "maybe"}}
    with pytest.raises(InputError) as info:
        load_bundle(_write(tmp_path / "b.yaml", bundle_data))
    assert info.value.problems == [
        "reference.criterion_outcomes.C1: Input should be 'pass' or 'fail'",
        "rubric.criteria[1].points: Input should be a valid number, "
        "unable to parse string as a number",
    ]


def test_markdown_rubric_is_resolved_and_namespace_checked(
    tmp_path: Path, bundle_data: dict[str, Any]
) -> None:
    (tmp_path / "rubric.md").write_text(
        "id: MD\ntotal_points: 10\npass_threshold: 5\n- C1 (10 pts; covers R1): Lowercases\n",
        encoding="utf-8",
    )
    bundle_data["rubric"] = {"markdown": "rubric.md"}
    loaded = load_bundle(_write(tmp_path / "b.yaml", bundle_data))
    assert loaded.bundle.rubric.id == "MD"

    (tmp_path / "rubric.md").write_text(
        "id: MD\ntotal_points: 10\npass_threshold: 5\n- R1 (10 pts): clashes with requirement\n",
        encoding="utf-8",
    )
    with pytest.raises(InputError, match="used for both a requirement and a criterion"):
        load_bundle(tmp_path / "b.yaml")


@pytest.mark.parametrize("ref", ["../outside.md", "/etc/passwd", "sub/../../outside.md"])
def test_referenced_files_must_stay_inside_bundle_dir(
    tmp_path: Path, bundle_data: dict[str, Any], ref: str
) -> None:
    inner = tmp_path / "inner"
    inner.mkdir()
    (tmp_path / "outside.md").write_text("id: X\n", encoding="utf-8")
    bundle_data["rubric"] = {"markdown": ref}
    with pytest.raises(InputError, match=r"relative paths|escapes the bundle directory"):
        load_bundle(_write(inner / "b.yaml", bundle_data))


def test_junit_results_are_loaded(tmp_path: Path, bundle_data: dict[str, Any]) -> None:
    (tmp_path / "results.xml").write_text(
        '<testsuite><testcase classname="t" name="test_a"/></testsuite>', encoding="utf-8"
    )
    bundle_data["reference"] = {"expected_behaviour": "x", "test_results": "results.xml"}
    loaded = load_bundle(_write(tmp_path / "b.yaml", bundle_data))
    assert loaded.test_results is not None
    assert loaded.test_results.lookup("t::test_a") is TestStatus.PASSED


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("b.yaml", "task: [unclosed", "line 1: invalid YAML"),
        ("b.json", "{", "line 1: invalid JSON"),
        ("b.toml", "x = 1", "unsupported file type '.toml'"),
        ("b.yaml", "- just\n- a list\n", "top level must be a mapping"),
        ("b.yaml", "!!python/object/apply:os.system ['echo pwned']", "invalid YAML"),
    ],
)
def test_unreadable_inputs(tmp_path: Path, name: str, content: str, message: str) -> None:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    with pytest.raises(InputError, match=message):
        load_bundle(path)


def test_missing_and_oversized_and_binary_files(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="cannot read file"):
        load_bundle(tmp_path / "missing.yaml")
    big = tmp_path / "big.yaml"
    big.write_text("x" * (MAX_INPUT_BYTES + 1), encoding="utf-8")
    with pytest.raises(InputError, match="limit is"):
        load_bundle(big)
    binary = tmp_path / "bin.yaml"
    binary.write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(InputError, match="not valid UTF-8"):
        load_bundle(binary)
