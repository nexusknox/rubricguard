from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest
import yaml

from rubricguard.catalog import RULES
from rubricguard.cli import EXIT_FINDINGS, EXIT_INPUT, EXIT_OK, main
from rubricguard.schemas import SCHEMA_MODELS, render_schema

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"


def _write(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_clean_bundle_exits_zero_with_markdown(
    tmp_path: Path, bundle_data: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["audit", str(_write(tmp_path, bundle_data))]) == EXIT_OK
    out, err = capsys.readouterr()
    assert out.startswith("# RubricGuard audit: `RB1` (task `T1`)")
    assert "**Verdict: PASS**" in out
    assert "verdict: pass" in err


def test_json_report_matches_published_schema(
    tmp_path: Path, bundle_data: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    bundle_data["rubric"]["criteria"][0]["covers"] = ["R404"]
    assert main(["audit", str(_write(tmp_path, bundle_data)), "--format", "json"]) == 1
    report = json.loads(capsys.readouterr().out)
    schema = json.loads((SCHEMA_DIR / "audit-report.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(report, schema)
    assert report["verdict"] == "fail"
    by_rule = {f["rule_id"]: f for f in report["findings"]}
    assert set(by_rule) == {"RG-ALN-001", "RG-STR-001"}  # R1 is now also uncovered
    assert len(by_rule["RG-STR-001"]["fingerprint"]) == 16


@pytest.mark.parametrize(
    ("fail_on", "expected"),
    [("critical", EXIT_OK), ("error", EXIT_OK), ("warning", EXIT_FINDINGS), ("never", EXIT_OK)],
)
def test_fail_on_threshold(
    tmp_path: Path, bundle_data: dict[str, Any], fail_on: str, expected: int
) -> None:
    # One warning-level finding: a zero-point criterion.
    bundle_data["rubric"]["criteria"].append(
        {"id": "C3", "text": "Returns `x`", "points": 0, "covers": ["R1"]}
    )
    assert main(["audit", str(_write(tmp_path, bundle_data)), "--fail-on", fail_on]) == expected


def test_output_file(tmp_path: Path, bundle_data: dict[str, Any]) -> None:
    out = tmp_path / "report.md"
    assert main(["audit", str(_write(tmp_path, bundle_data)), "-o", str(out)]) == EXIT_OK
    assert "## Findings" in out.read_text(encoding="utf-8")


def test_input_errors_exit_two_with_located_problems(
    tmp_path: Path, bundle_data: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    bundle_data["rubric"]["criteria"][0]["points"] = -1
    assert main(["audit", str(_write(tmp_path, bundle_data))]) == EXIT_INPUT
    out, err = capsys.readouterr()
    assert out == ""
    assert "rubric.criteria[0].points: Input should be greater than or equal to 0" in err


def test_rules_command_lists_catalog(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules"]) == EXIT_OK
    lines = capsys.readouterr().out.splitlines()
    assert [line.split("\t")[0] for line in lines] == list(RULES)


def test_schema_command_writes_current_schemas(tmp_path: Path) -> None:
    assert main(["schema", "--out", str(tmp_path)]) == EXIT_OK
    for name, model in SCHEMA_MODELS.items():
        assert (tmp_path / name).read_text(encoding="utf-8") == render_schema(model)
