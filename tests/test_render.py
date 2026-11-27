from __future__ import annotations

from typing import Any

from rubricguard import catalog
from rubricguard.findings import Confidence, FindingSource, Severity
from rubricguard.render import code_span, render_markdown

from helpers import audit_data


def test_clean_report_sections(bundle_data: dict[str, Any]) -> None:
    md = render_markdown(audit_data(bundle_data))
    assert "No findings." in md
    assert "| R1 | must | given | C1 | - | Lowercase the title |" in md
    assert "| C1 | required | 5 | no | checkable | no |" in md
    assert "Advisory analysis" not in md


def test_findings_render_with_explanation_evidence_and_fingerprint(
    bundle_data: dict[str, Any],
) -> None:
    bundle_data["rubric"]["criteria"][0]["covers"] = ["R9"]
    report = audit_data(bundle_data)
    md = render_markdown(report)
    finding = report.findings[0]
    assert f"### 1. [ERROR] {finding.rule_id}: {finding.title}" in md
    assert f"- **Why it matters:** {finding.explanation}" in md
    assert "- **Evidence:** `covers: R9`" in md
    assert f"`{finding.fingerprint}`" in md


def test_untrusted_text_cannot_break_tables(bundle_data: dict[str, Any]) -> None:
    bundle_data["task"]["requirements"][0]["text"] = "Lowercase | the\ntitle"
    md = render_markdown(audit_data(bundle_data))
    assert "| Lowercase \\| the title |" in md


def test_code_spans_survive_backticks_in_evidence() -> None:
    assert code_span("plain") == "`plain`"
    assert code_span("has `tick`") == "`` has `tick` ``"
    assert code_span("a`b") == "``a`b``"


def test_advisory_section_is_separate(bundle_data: dict[str, Any]) -> None:
    report = audit_data(bundle_data)
    advisory = catalog.STR_ZERO_POINTS.finding(
        severity=Severity.WARNING, confidence=Confidence.LOW, message="llm says hi"
    ).model_copy(update={"source": FindingSource.ADVISORY})
    md = render_markdown(
        report.model_copy(update={"advisory_findings": [advisory], "advisory_errors": ["timeout"]})
    )
    assert "## Advisory analysis (not part of the verdict)" in md
    assert "llm says hi" in md
    assert "- Analyser error: timeout" in md
    assert "**Verdict: PASS**" in md
