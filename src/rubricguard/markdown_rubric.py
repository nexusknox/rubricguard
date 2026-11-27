"""A deliberately small, strict Markdown rubric format.

Example::

    # Rate limiter rubric
    id: RL-RUBRIC
    total_points: 100
    pass_threshold: 70

    - C1 (30 pts; covers R1; tests tests/test_rl.py::test_burst; gating): Rejects request 11 of 10
      - pass if: the 11th request inside one window returns HTTP 429

Attributes inside the parentheses are separated by ``;``. The first must be the
points (``N pts``). Others: ``covers A, B``, ``tests x, y`` (implies automated),
``automated``/``manual``/``hybrid``, ``required``/``bonus``/``penalty``, ``gating``.

Any line the parser does not recognise is an error. Silently skipping text would
let a criterion disappear from the audit without anyone noticing.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from rubricguard.bundle import Rubric
from rubricguard.errors import InputError

_CRITERION = re.compile(r"^- (?P<id>\S+) \((?P<attrs>[^()]*)\):\s*(?P<text>\S.*)$")
_PASS_IF = re.compile(r"^\s+- pass if:\s*(?P<text>\S.*)$", re.IGNORECASE)
_HEADER = re.compile(r"^(?P<key>[a-z_]+):\s*(?P<value>\S.*)$")
_POINTS = re.compile(r"^(?P<n>\d+(?:\.\d+)?)\s*(?:pts?|points?)$")
_HEADER_KEYS = {"id", "total_points", "pass_threshold"}
_KINDS = {"required", "bonus", "penalty"}
_METHODS = {"automated", "manual", "hybrid"}


def _split_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_attrs(attrs: str, lineno: int, problems: list[str]) -> dict[str, Any]:
    parts = [p.strip() for p in attrs.split(";")]
    out: dict[str, Any] = {}
    points = _POINTS.match(parts[0]) if parts else None
    if not points:
        problems.append(f"line {lineno}: first attribute must be the points, e.g. '10 pts'")
        return out
    out["points"] = float(points["n"])
    method: str | None = None
    tests: list[str] = []
    for part in parts[1:]:
        word, _, rest = part.partition(" ")
        if word == "covers" and rest.strip():
            out["covers"] = _split_list(rest)
        elif word == "tests" and rest.strip():
            tests = _split_list(rest)
        elif part in _KINDS:
            out["kind"] = part
        elif part in _METHODS:
            method = part
        elif part == "gating":
            out["gating"] = True
        else:
            problems.append(f"line {lineno}: unknown attribute {part!r}")
    if tests or method:
        out["verification"] = {"method": method or "automated", "tests": tests}
    return out


class _Parser:
    def __init__(self) -> None:
        self.problems: list[str] = []
        self.header: dict[str, str] = {}
        self.title: str | None = None
        self.criteria: list[dict[str, Any]] = []
        self.criterion_lines: list[int] = []

    def line(self, lineno: int, line: str) -> None:
        if not line.strip():
            return
        if line.startswith("#"):
            if self.title is None and line.startswith("# "):
                self.title = line[2:].strip()
        elif m := _CRITERION.match(line):
            entry: dict[str, Any] = {"id": m["id"], "text": m["text"].strip()}
            entry.update(_parse_attrs(m["attrs"], lineno, self.problems))
            self.criteria.append(entry)
            self.criterion_lines.append(lineno)
        elif m := _PASS_IF.match(line):
            self._pass_if(lineno, m["text"].strip())
        elif (m := _HEADER.match(line)) and m["key"] in _HEADER_KEYS:
            self._header(lineno, m["key"], m["value"].strip())
        else:
            self.problems.append(f"line {lineno}: unrecognised line: {line.strip()[:60]!r}")

    def _pass_if(self, lineno: int, text: str) -> None:
        if not self.criteria:
            self.problems.append(f"line {lineno}: 'pass if' must follow a criterion")
        elif "pass_condition" in self.criteria[-1]:
            self.problems.append(f"line {lineno}: criterion already has a pass condition")
        else:
            self.criteria[-1]["pass_condition"] = text

    def _header(self, lineno: int, key: str, value: str) -> None:
        if self.criteria:
            self.problems.append(f"line {lineno}: header {key!r} must precede criteria")
        elif key in self.header:
            self.problems.append(f"line {lineno}: duplicate header {key!r}")
        else:
            self.header[key] = value

    def located_model_errors(self, exc: ValidationError) -> list[str]:
        located = []
        for err in exc.errors():
            loc = err["loc"]
            if len(loc) >= 2 and loc[0] == "criteria" and isinstance(loc[1], int):
                field = ".".join(str(p) for p in loc[2:]) or "criterion"
                located.append(f"line {self.criterion_lines[loc[1]]}: {field}: {err['msg']}")
            else:
                located.append(f"{'.'.join(str(p) for p in loc) or 'rubric'}: {err['msg']}")
        return located


def parse_markdown_rubric(text: str, source: str = "<markdown>") -> Rubric:
    parser = _Parser()
    for lineno, raw in enumerate(text.splitlines(), start=1):
        parser.line(lineno, raw.rstrip())
    for key in sorted(_HEADER_KEYS - parser.header.keys()):
        parser.problems.append(f"missing header {key!r}")
    if parser.problems:
        raise InputError(source, parser.problems)

    data = {**parser.header, "title": parser.title, "criteria": parser.criteria}
    try:
        return Rubric.model_validate(data)
    except ValidationError as exc:
        raise InputError(source, parser.located_model_errors(exc)) from exc
