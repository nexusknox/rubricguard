"""Documentation must describe the rules that actually exist."""

from __future__ import annotations

import re
from pathlib import Path

from rubricguard.catalog import RULES

ROOT = Path(__file__).resolve().parents[1]


def test_rule_catalog_doc_matches_code() -> None:
    doc = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
    documented = re.findall(r"^### (RG-[A-Z]{3}-\d{3}): (.+)$", doc, flags=re.MULTILINE)
    assert documented == [(r.id, r.title) for r in RULES.values()]
    for rule in RULES.values():
        assert rule.explanation in doc
        assert rule.suggestion in doc


def test_rule_ids_mentioned_anywhere_in_docs_exist() -> None:
    texts = [
        p.read_text(encoding="utf-8")
        for p in [
            ROOT / "README.md",
            *(ROOT / "docs").rglob("*.md"),
            ROOT / "examples" / "README.md",
        ]
    ]
    mentioned = {m for t in texts for m in re.findall(r"RG-[A-Z]{3}-\d{3}", t)}
    assert mentioned <= set(RULES), sorted(mentioned - set(RULES))
