"""Normalise task statements and criteria into comparable claims.

A claim records *what* behaviour a statement is about (its terms), whether the
statement wants that behaviour (``desired``), and any numeric bounds it sets.
Contradiction checks compare claims; they never interpret meaning beyond this.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from rubricguard.bundle import CriterionKind
from rubricguard.context import AuditContext
from rubricguard.signals import criterion_text
from rubricguard.text import STOPWORDS, stem, tokens

# -- polarity ---------------------------------------------------------------

_NEGATORS = frozenset(
    "not no never without avoid avoids avoiding doesn don isn aren won cannot mustn shouldn "
    "wasn weren hasn haven didn neither nor".split()
)
_ANTONYMS = {  # stem -> canonical stem; mapping flips polarity
    "reject": "accept",
    "deny": "allow",
    "block": "allow",
    "forbid": "allow",
    "exclud": "includ",
    "disabl": "enabl",
    "drop": "keep",
    "discard": "keep",
    "ignor": "handl",
    "omit": "includ",
}
_COMPARISON_WORDS = frozenset(
    "within under over above below least most exceed exceeds maximum minimum max min than "
    "fewer greater exactly equal up".split()
)
_FILLER = frozenset(
    """
    a an the and or of to in on for with by from at as is are be it its this that
    must shall should may will can could need needs has have do does t s
    solution submission implementation code program function candidate
    """.split()
)


def differ_in_numbers(a: frozenset[str], b: frozenset[str]) -> bool:
    """'returns 400 for invalid input' and 'returns 500 for invalid input' are different
    behaviours, not opposite views of one behaviour."""
    return any(t.isdigit() for t in a - b) and any(t.isdigit() for t in b - a)


def polarity_terms(text: str) -> tuple[bool, frozenset[str]]:
    """Return (positive, terms). Each negator or antonym flips polarity once."""
    positive = True
    out = set()
    for tok in tokens(text):
        if tok in _NEGATORS:
            positive = not positive
            continue
        if tok in _FILLER or tok in STOPWORDS or tok in _COMPARISON_WORDS or len(tok) < 2:
            continue
        s = stem(tok)
        if s in _ANTONYMS:
            s = _ANTONYMS[s]
            positive = not positive
        out.add(s)
    return positive, frozenset(out)


# -- numeric bounds ---------------------------------------------------------

_TIME = {
    "ms": 1.0,
    "millisecond": 1.0,
    "milliseconds": 1.0,
    "s": 1000.0,
    "sec": 1000.0,
    "secs": 1000.0,
    "second": 1000.0,
    "seconds": 1000.0,
    "min": 60000.0,
    "mins": 60000.0,
    "minute": 60000.0,
    "minutes": 60000.0,
}
_SIZE = {"b": 1.0, "byte": 1.0, "bytes": 1.0, "kb": 1e3, "mb": 1e6, "gb": 1e9}
_PERCENT = {"%": 1.0, "percent": 1.0}
_PER = r"(?:\s*(?:per|/|a|an|each)\s*(?P<per>second|sec|s|minute|min|hour|request|call|user|day))?"

_UPPER_INCL = [
    "at most",
    "no more than",
    "not more than",
    "maximum of",
    "max",
    "up to",
    "not exceed",
    "never exceed",
    "within",
    "<=",
    "≤",
]
_UPPER_EXCL = ["under", "less than", "fewer than", "below", "<"]
_LOWER_INCL = ["at least", "no less than", "not less than", "minimum of", "min", ">=", "≥"]
_LOWER_EXCL = ["more than", "over", "above", "greater than", "exceeds", "exceed", ">"]
_EXACT = ["exactly", "equal to", "=="]
_COMPARATORS = {
    **dict.fromkeys(_UPPER_INCL, "le"),
    **dict.fromkeys(_UPPER_EXCL, "lt"),
    **dict.fromkeys(_LOWER_INCL, "ge"),
    **dict.fromkeys(_LOWER_EXCL, "gt"),
    **dict.fromkeys(_EXACT, "eq"),
}
_COMPARATOR_RE = "|".join(re.escape(c) for c in sorted(_COMPARATORS, key=len, reverse=True))
_CONSTRAINT = re.compile(
    rf"(?P<cmp>(?<![\w<>=])(?:{_COMPARATOR_RE}))\s*(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>%|[a-z]+)?"
    + _PER,
    re.IGNORECASE,
)
_FLIP = {"lt": "ge", "le": "gt", "gt": "le", "ge": "lt"}


@dataclass(frozen=True)
class Interval:
    lo: float = -math.inf
    lo_incl: bool = False
    hi: float = math.inf
    hi_incl: bool = False

    @staticmethod
    def from_op(op: str, value: float) -> Interval:
        return {
            "lt": Interval(hi=value),
            "le": Interval(hi=value, hi_incl=True),
            "gt": Interval(lo=value),
            "ge": Interval(lo=value, lo_incl=True),
            "eq": Interval(lo=value, lo_incl=True, hi=value, hi_incl=True),
        }[op]

    def disjoint(self, other: Interval) -> bool:
        lo, lo_incl = max(
            (self.lo, self.lo_incl), (other.lo, other.lo_incl), key=lambda b: (b[0], not b[1])
        )
        hi, hi_incl = min(
            (self.hi, self.hi_incl), (other.hi, other.hi_incl), key=lambda b: (b[0], b[1])
        )
        return lo > hi or (lo == hi and not (lo_incl and hi_incl))

    def describe(self, unit: str) -> str:
        if self.lo == self.hi:
            return f"= {format_quantity(self.lo, unit)}"
        parts = []
        if self.lo != -math.inf:
            parts.append(f"{'>=' if self.lo_incl else '>'} {format_quantity(self.lo, unit)}")
        if self.hi != math.inf:
            parts.append(f"{'<=' if self.hi_incl else '<'} {format_quantity(self.hi, unit)}")
        return " and ".join(parts)


_SIZE_DISPLAY = ((1e9, "GB"), (1e6, "MB"), (1e3, "KB"))


def format_quantity(value: float, base_unit: str) -> str:
    """Values are stored in base units (ms, bytes); show sizes in the largest whole unit."""
    if base_unit == "B":
        for factor, name in _SIZE_DISPLAY:
            if abs(value) >= factor:
                return f"{value / factor:g} {name}"
        return f"{value:g} B"
    if base_unit == "ms":
        return f"{value:g} ms"
    return f"{value:g}{base_unit}"


@dataclass(frozen=True)
class Bound:
    dimension: str
    interval: Interval
    subject: frozenset[str]
    phrase: str
    base_unit: str


def _dimension(unit: str | None, per: str | None) -> tuple[str, float, str] | None:
    u = (unit or "").lower()
    known_unit = u in _TIME or u in _SIZE or u in _PERCENT
    if not known_unit and (u in _FILLER or u in STOPWORDS):
        u = ""  # "at least 3 and ..." has no unit, not the unit "and"
    if u in _TIME:
        dim, factor, base = "time", _TIME[u], "ms"
    elif u in _SIZE:
        dim, factor, base = "size", _SIZE[u], "B"
    elif u in _PERCENT:
        dim, factor, base = "percent", 1.0, "%"
    elif u:
        dim, factor, base = f"count:{stem(u)}", 1.0, f" {u}"
    else:
        return None  # a bare number has no comparable dimension
    if per:
        dim += f"/per-{stem(per.lower())}"
    return dim, factor, base


def numeric_bounds(text: str, *, invert: bool) -> list[Bound]:
    """Extract bounds. ``invert`` gives the bound that is *desired* when the text
    describes an undesired behaviour (a penalty or a prohibition)."""
    out = []
    for m in _CONSTRAINT.finditer(text):
        dim = _dimension(m["unit"], m["per"])
        if dim is None:
            continue
        name, factor, base = dim
        op = _COMPARATORS[m["cmp"].lower()]
        before = tokens(text[: m.start()])[-6:]
        # Comparators such as "no more than" carry their own negation; this catches
        # "must never take more than 200 ms" and "doesn't exceed 5 MB".
        negated = bool(_NEGATORS & set(before[-3:]))
        if negated != invert:  # exactly one inversion applies
            if op == "eq":
                continue  # the complement of an exact value is not one interval
            op = _FLIP[op]
        subject = frozenset(
            stem(t) for t in before if t not in _FILLER and t not in _NEGATORS and not t.isdigit()
        )
        out.append(
            Bound(
                name,
                Interval.from_op(op, float(m["num"]) * factor),
                subject,
                m.group(0).strip(),
                base,
            )
        )
    return out


# -- claims -----------------------------------------------------------------


@dataclass(frozen=True)
class Claim:
    location: str
    kind: str  # "criterion", "requirement" or "prohibited"
    text: str
    desired: bool
    terms: frozenset[str]
    bounds: list[Bound] = field(default_factory=list)

    @property
    def is_task(self) -> bool:
        return self.kind != "criterion"


def build_claims(ctx: AuditContext) -> list[Claim]:
    claims = []
    for r in ctx.requirements:
        positive, t = polarity_terms(r.text)
        claims.append(
            Claim(
                f"requirement:{r.id}",
                "requirement",
                r.text,
                positive,
                t,
                numeric_bounds(r.text, invert=False),
            )
        )
    for i, p in enumerate(ctx.bundle.task.prohibited, start=1):
        positive, t = polarity_terms(p)
        claims.append(
            Claim(
                f"prohibited:{i}", "prohibited", p, not positive, t, numeric_bounds(p, invert=True)
            )
        )
    for c in ctx.criteria:
        text = criterion_text(c)
        positive, t = polarity_terms(text)
        penalty = c.kind is CriterionKind.PENALTY
        claims.append(
            Claim(
                f"criterion:{c.id}",
                "criterion",
                text,
                positive != penalty,
                t,
                numeric_bounds(text, invert=penalty),
            )
        )
    return claims
