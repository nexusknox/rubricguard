"""JSON Schema export for RubricGuard's file formats.

The Pydantic models are the source of truth; the committed files under
``schemas/`` are generated from them and a test fails if they drift.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from rubricguard.bundle import BundleDocument

SCHEMA_MODELS: dict[str, type[BaseModel]] = {
    "audit-bundle.schema.json": BundleDocument,
}


def render_schema(model: type[BaseModel]) -> str:
    schema: dict[str, Any] = model.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def export_schemas(directory: Path) -> list[Path]:
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for filename, model in SCHEMA_MODELS.items():
        path = directory / filename
        path.write_text(render_schema(model), encoding="utf-8")
        written.append(path)
    return written
