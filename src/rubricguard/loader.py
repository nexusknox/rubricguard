"""Load an audit bundle from disk.

Files referenced by a bundle (a Markdown rubric, JUnit results) must live inside
the bundle's directory. A bundle is input from a rubric author, and confining
its references keeps it from reading arbitrary files from the auditor's machine.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from rubricguard.bundle import AuditBundle, BundleDocument, RubricRef
from rubricguard.errors import InputError, validation_problems
from rubricguard.junit import TestResults, parse_junit
from rubricguard.markdown_rubric import parse_markdown_rubric
from rubricguard.review import ReviewFile

MAX_INPUT_BYTES = 1_000_000


@dataclass(frozen=True)
class LoadedBundle:
    bundle: AuditBundle
    source: Path
    test_results: TestResults | None = None


def _read_text(path: Path) -> str:
    try:
        size = path.stat().st_size
        if size > MAX_INPUT_BYTES:
            raise InputError(str(path), [f"file is {size} bytes; limit is {MAX_INPUT_BYTES}"])
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(str(path), [f"cannot read file: {exc.strerror or exc}"]) from exc
    except UnicodeDecodeError as exc:
        raise InputError(str(path), ["file is not valid UTF-8"]) from exc


def _parse_data(path: Path, text: str) -> Any:
    suffix = path.suffix.lower()
    try:
        if suffix in {".yaml", ".yml"}:
            return yaml.safe_load(text)
        if suffix == ".json":
            return json.loads(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f"line {mark.line + 1}: " if mark is not None else ""
        raise InputError(str(path), [f"{where}invalid YAML: {exc}"]) from exc
    except json.JSONDecodeError as exc:
        raise InputError(str(path), [f"line {exc.lineno}: invalid JSON: {exc.msg}"]) from exc
    raise InputError(str(path), [f"unsupported file type {suffix!r}; use .yaml, .yml or .json"])


def resolve_inside(base_dir: Path, relative: str, source: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute():
        raise InputError(source, [f"{relative!r}: referenced files must be relative paths"])
    resolved = (base_dir / candidate).resolve()
    if not resolved.is_relative_to(base_dir.resolve()):
        raise InputError(source, [f"{relative!r}: path escapes the bundle directory"])
    return resolved


def load_bundle(path: Path) -> LoadedBundle:
    source = str(path)
    data = _parse_data(path, _read_text(path))
    if not isinstance(data, dict):
        raise InputError(source, ["top level must be a mapping"])
    try:
        document = BundleDocument.model_validate(data)
    except ValidationError as exc:
        raise InputError(source, validation_problems(exc)) from exc

    base_dir = path.resolve().parent
    rubric = document.rubric
    if isinstance(rubric, RubricRef):
        md_path = resolve_inside(base_dir, rubric.markdown, source)
        rubric = parse_markdown_rubric(_read_text(md_path), source=str(md_path))

    try:
        bundle = AuditBundle.model_validate(
            {**document.model_dump(exclude={"rubric"}), "rubric": rubric.model_dump()}
        )
    except ValidationError as exc:
        raise InputError(source, validation_problems(exc)) from exc

    results = None
    if bundle.reference is not None and bundle.reference.test_results is not None:
        xml_path = resolve_inside(base_dir, bundle.reference.test_results, source)
        results = parse_junit(_read_text(xml_path), source=str(xml_path))

    return LoadedBundle(bundle=bundle, source=path, test_results=results)


def load_reviews(path: Path) -> ReviewFile:
    data = _parse_data(path, _read_text(path))
    if not isinstance(data, dict):
        raise InputError(str(path), ["top level must be a mapping"])
    try:
        return ReviewFile.model_validate(data)
    except ValidationError as exc:
        raise InputError(str(path), validation_problems(exc)) from exc
