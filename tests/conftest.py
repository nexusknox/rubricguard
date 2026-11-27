from __future__ import annotations

import copy
from typing import Any

import pytest

_MINIMAL: dict[str, Any] = {
    "version": 1,
    "task": {
        "id": "T1",
        "title": "Slugify titles",
        "description": "Write slugify(title) that lowercases and replaces spaces with hyphens.",
        "requirements": [
            {"id": "R1", "text": "Lowercase the title", "level": "must"},
            {"id": "R2", "text": "Replace spaces with hyphens", "level": "must"},
        ],
    },
    "rubric": {
        "id": "RB1",
        "total_points": 10,
        "pass_threshold": 10,
        "criteria": [
            {"id": "C1", "text": "Returns `a-b` for `A B`", "points": 5, "covers": ["R1"]},
            {"id": "C2", "text": "Returns `x-y-z` for `x y z`", "points": 5, "covers": ["R2"]},
        ],
    },
}


@pytest.fixture
def bundle_data() -> dict[str, Any]:
    """A fresh, minimal, valid bundle as plain data; tests mutate their own copy."""
    return copy.deepcopy(_MINIMAL)
