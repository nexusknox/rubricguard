"""Golden tests over the example bundles: expectations and committed reports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from rubricguard.engine import audit
from rubricguard.findings import AuditReport
from rubricguard.loader import load_bundle
from rubricguard.render import render_markdown

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NAMES = sorted(p.name for p in EXAMPLES.iterdir() if (p / "bundle.yaml").exists())


def _audit(name: str) -> AuditReport:
    loaded = load_bundle(EXAMPLES / name / "bundle.yaml")
    return audit(loaded.bundle, loaded.test_results)


def _expected(name: str) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((EXAMPLES / name / "expected.yaml").read_text())
    return data


def test_all_five_examples_are_present() -> None:
    assert NAMES == ["ambiguous", "contradictory", "incomplete", "superficial-success", "valid"]


@pytest.mark.parametrize("name", NAMES)
def test_example_meets_its_expectations(name: str) -> None:
    report = _audit(name)
    expected = _expected(name)
    fired = {f.rule_id for f in report.findings}

    assert report.verdict == expected["verdict"]
    missing = [r for r in expected["must_fire"] if r not in fired]
    assert not missing, f"{name}: expected rules did not fire: {missing}"
    unwanted = sorted(r for r in fired for p in expected["must_not_fire"] if r.startswith(p))
    assert not unwanted, f"{name}: unexpected rules fired: {unwanted}"
    if "max_findings" in expected:
        assert len(report.findings) <= expected["max_findings"]


@pytest.mark.parametrize("name", NAMES)
def test_committed_report_is_current(name: str) -> None:
    committed = (EXAMPLES / name / "report.md").read_text(encoding="utf-8")
    assert committed == render_markdown(_audit(name)), (
        f"examples/{name}/report.md is stale; regenerate it (see examples/README.md)"
    )
