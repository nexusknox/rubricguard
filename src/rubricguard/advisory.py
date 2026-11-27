"""Optional advisory analysers (for example, an LLM reviewer).

Advisory analysis can *add* observations for a human to consider. It can never
replace, remove or override deterministic validation:

- analysers return ``AdvisoryNote`` objects, not findings, so they cannot pick a rule
  id, claim to be deterministic, or set their own confidence;
- notes become ``RG-ADV-001`` findings with ``source=advisory`` and ``confidence=low``,
  severity capped at ``warning``, kept in a separate list;
- the verdict is computed from deterministic findings before any analyser runs;
- analysers receive frozen inputs, so they cannot edit the bundle or the findings;
- an analyser that raises or returns malformed output is recorded in
  ``advisory_errors`` and the audit still completes.

No analyser that calls a real model ships with RubricGuard.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from rubricguard import catalog
from rubricguard.bundle import AuditBundle
from rubricguard.findings import Confidence, Finding, FindingSource, Severity

_HINTS = {"info": Severity.INFO, "warning": Severity.WARNING}


class AdvisoryNote(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    message: str = Field(min_length=1, max_length=2000)
    locations: tuple[str, ...] = ()
    severity_hint: Literal["info", "warning", "error", "critical"] = "info"
    """Higher hints are accepted but capped at warning: advisory output is unverified."""


class AdvisoryAnalyzer(Protocol):
    name: str

    def analyze(
        self, bundle: AuditBundle, findings: tuple[Finding, ...]
    ) -> Sequence[AdvisoryNote | dict[str, Any]]: ...


def _to_finding(analyzer: str, note: AdvisoryNote) -> Finding:
    severity = _HINTS.get(note.severity_hint, Severity.WARNING)
    return catalog.ADV_NOTE.finding(
        severity=severity,
        confidence=Confidence.LOW,
        message=f"[{analyzer}] {note.message}",
        locations=note.locations,
        evidence=[f"analyzer={analyzer}", f"severity_hint={note.severity_hint}"],
    ).model_copy(update={"source": FindingSource.ADVISORY})


def run_advisors(
    analyzers: Sequence[AdvisoryAnalyzer], bundle: AuditBundle, findings: Sequence[Finding]
) -> tuple[list[Finding], list[str]]:
    frozen = tuple(findings)
    notes: list[Finding] = []
    errors: list[str] = []
    for analyzer in analyzers:
        name = getattr(analyzer, "name", type(analyzer).__name__)
        try:
            output = list(analyzer.analyze(bundle, frozen))
        except Exception as exc:  # an analyser must never break the audit
            # Includes pydantic's error for an attempt to modify the frozen bundle.
            first_line = str(exc).splitlines()[0] if str(exc) else ""
            errors.append(f"{name}: {type(exc).__name__}: {first_line}".rstrip(": "))
            continue
        try:
            parsed = [AdvisoryNote.model_validate(item) for item in output]
        except ValidationError as exc:
            errors.append(f"{name}: malformed output ({exc.error_count()} error(s))")
            continue
        notes += [_to_finding(name, note) for note in parsed]
    return notes, errors
