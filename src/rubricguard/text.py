"""Small, predictable text utilities used by the heuristic rules.

These are intentionally simple (no NLP models): every match can be explained by
pointing at shared words, and results never change between runs or machines.
"""

from __future__ import annotations

import re
from functools import lru_cache

_TOKEN = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    """
    a an the and or but nor of to in on for with by from at as into onto per via
    is are was were be been being it its this that these those there their they them
    must shall should may might will would can could need needs has have having do does
    not no never only also any all each every some such than then when where which who
    if else so very just same other own more most less least
    solution submission implementation code program function candidate model answer
    """.split()
)

# Like Porter: "stopped" -> "stop", but "missed" stays "miss" (l, s and z are exempt).
_DOUBLE_CONSONANT = re.compile(r"([b-df-hj-km-np-rtv-y])\1$")


@lru_cache(maxsize=4096)
def stem(word: str) -> str:
    """Strip common English inflections so 'limits', 'limited' and 'limiting' match."""
    w = word
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 3 and w.endswith("es") and (w[-3] in "sxz" or w[-4:-2] in {"ch", "sh"}):
        w = w[:-2]
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    for suffix in ("ing", "ed"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            w = w[: -len(suffix)]
            if _DOUBLE_CONSONANT.search(w):
                w = w[:-1]
            break
    if len(w) > 3 and w.endswith("e"):
        w = w[:-1]
    return w


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def terms(text: str) -> frozenset[str]:
    """Content words, stemmed. Numbers are kept: '404' and '500' must not match."""
    return frozenset(stem(t) for t in tokens(text) if t not in STOPWORDS and len(t) > 1)


def containment(needle: frozenset[str], haystack: frozenset[str]) -> float:
    """Fraction of ``needle``'s terms that also appear in ``haystack``."""
    if not needle:
        return 0.0
    return len(needle & haystack) / len(needle)


def overlap(a: frozenset[str], b: frozenset[str]) -> float:
    """Shared terms relative to the smaller set (symmetric containment)."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9`\"'(])")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def statements(text: str) -> list[str]:
    """Split prose into statements: one per bullet/numbered item, else one per sentence."""
    out: list[str] = []
    for raw_line in text.splitlines():
        line = _BULLET.sub("", raw_line).strip()
        if not line:
            continue
        out.extend(s.strip() for s in _SENTENCE_BREAK.split(line) if s.strip())
    return out
