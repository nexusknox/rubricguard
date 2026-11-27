"""Lexical signals about a criterion's wording, shared by several rule modules.

Every signal returns the matched text so findings can show their evidence.
"""

from __future__ import annotations

import re

from rubricguard.bundle import Criterion


def criterion_text(c: Criterion) -> str:
    return f"{c.text} {c.pass_condition or ''}".strip()


def _phrases(*words: str) -> re.Pattern[str]:
    alternatives = "|".join(sorted((re.escape(w) for w in words), key=len, reverse=True))
    return re.compile(rf"(?<![\w-])(?:{alternatives})(?![\w-])", re.IGNORECASE)


VAGUE = _phrases(
    "appropriate",
    "appropriately",
    "proper",
    "properly",
    "correctly",
    "good",
    "well",
    "clean",
    "cleanly",
    "clear",
    "clearly",
    "reasonable",
    "reasonably",
    "efficient",
    "efficiently",
    "robust",
    "robustly",
    "readable",
    "intuitive",
    "user-friendly",
    "nice",
    "elegant",
    "adequate",
    "adequately",
    "sufficient",
    "sufficiently",
    "effective",
    "effectively",
    "optimal",
    "sensible",
    "meaningful",
    "gracefully",
    "high quality",
    "high-quality",
    "best practices",
    "well-structured",
    "well structured",
    "maintainable",
    "as needed",
    "if necessary",
    "where appropriate",
    "as appropriate",
    "fast",
    "quickly",
    "performant",
    "scalable",
    "secure",
    "securely",
)
OPEN_LIST = _phrases(
    "etc",
    "etc.",
    "such as",
    "e.g.",
    "e.g",
    "for example",
    "and so on",
    "among others",
    "including but not limited to",
    "or similar",
)
AND_OR = _phrases("and/or")
COMPARATIVE = _phrases(
    "faster",
    "slower",
    "better",
    "worse",
    "improved",
    "smaller",
    "larger",
    "simpler",
    "cleaner",
    "more efficient",
    "less memory",
    "more readable",
    "more robust",
)

_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:\s*(?:%|ms|s|seconds?|kb|mb|gb|x))?\b", re.I)
# Single quotes only count around a single token, so apostrophes ("user's ... doesn't")
# are not mistaken for a quoted literal.
_LITERAL = re.compile(r"`[^`]+`|\"[^\"]+\"|(?<!\w)'[^'\s]+'(?!\w)")
_IDENTIFIER = re.compile(r"\b(?:[a-z]+_[a-z0-9_]+|[a-z]+[A-Z][A-Za-z0-9]*|\w+\(\))")
_HTTP = re.compile(r"\b(?:GET|POST|PUT|PATCH|DELETE|HTTP)\b")


def anchors(c: Criterion) -> list[str]:
    """Concrete, checkable details in a criterion: numbers, literals, code identifiers,
    HTTP verbs or linked tests. A criterion with none relies on grader judgement."""
    text = criterion_text(c)
    found: list[str] = []
    for pattern in (_LITERAL, _NUMBER, _IDENTIFIER, _HTTP):
        found += [m.group(0) for m in pattern.finditer(text)]
    found += [f"test:{t}" for t in c.verification.tests]
    return found


def matches(pattern: re.Pattern[str], text: str) -> list[str]:
    seen: dict[str, None] = {}
    for m in pattern.finditer(text):
        seen.setdefault(m.group(0).lower(), None)
    return list(seen)
