"""Shared test helpers (kept out of conftest so tests can import them explicitly)."""

from __future__ import annotations

from typing import Any

from rubricguard.bundle import AuditBundle
from rubricguard.engine import audit
from rubricguard.findings import AuditReport


def audit_data(data: dict[str, Any]) -> AuditReport:
    """Validate plain bundle data and audit it."""
    return audit(AuditBundle.model_validate(data))


def rule_ids(report: AuditReport) -> list[str]:
    return [f.rule_id for f in report.findings]
