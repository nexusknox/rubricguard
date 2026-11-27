from __future__ import annotations

import math

import pytest

from rubricguard.claims import (
    Interval,
    differ_in_numbers,
    format_quantity,
    numeric_bounds,
    polarity_terms,
)


@pytest.mark.parametrize(
    ("a", "b", "disjoint"),
    [
        (("le", 5), ("ge", 5), False),
        (("lt", 5), ("ge", 5), True),
        (("le", 5), ("gt", 5), True),
        (("eq", 5), ("le", 5), False),
        (("eq", 5), ("eq", 6), True),
        (("lt", 10), ("gt", 2), False),
        (("le", 200), ("ge", 500), True),
    ],
)
def test_interval_disjointness(a: tuple[str, float], b: tuple[str, float], disjoint: bool) -> None:
    x, y = Interval.from_op(*a), Interval.from_op(*b)
    assert x.disjoint(y) is disjoint
    assert y.disjoint(x) is disjoint


def _one(text: str, *, invert: bool = False) -> tuple[str, Interval]:
    [bound] = numeric_bounds(text, invert=invert)
    return bound.dimension, bound.interval


@pytest.mark.parametrize(
    ("text", "dimension", "interval"),
    [
        ("Must respond within 200 ms", "time", Interval(hi=200, hi_incl=True)),
        ("Response time is at least 0.5 s", "time", Interval(lo=500, lo_incl=True)),
        ("Must never take more than 2 seconds", "time", Interval(hi=2000, hi_incl=True)),
        ("Upload size doesn't exceed 5 MB", "size", Interval(hi=5e6, hi_incl=True)),
        (
            "Allows at most 10 requests per second",
            "count:request/per-second",
            Interval(hi=10, hi_incl=True),
        ),
        ("Retries fewer than 3 times", "count:tim", Interval(hi=3)),
        ("Accuracy is exactly 100%", "percent", Interval(100, True, 100, True)),
    ],
)
def test_numeric_bounds(text: str, dimension: str, interval: Interval) -> None:
    assert _one(text) == (dimension, interval)


def test_bare_numbers_and_filler_units_are_ignored() -> None:
    assert (
        numeric_bounds("Returns at least 3 and at most 5 retries", invert=False)[0].dimension
        == "count:retry"
    )
    assert len(numeric_bounds("Returns at least 3 and at most 5 retries", invert=False)) == 1
    assert numeric_bounds("Score is at least 3", invert=False) == []


def test_inversion_for_penalties_and_prohibitions() -> None:
    assert _one("Takes more than 500 ms", invert=True) == ("time", Interval(hi=500, hi_incl=True))
    # A penalty for *not* meeting a bound wants the bound itself.
    assert _one("Does not respond within 2 s", invert=True) == (
        "time",
        Interval(hi=2000, hi_incl=True),
    )
    assert numeric_bounds("Uses exactly 3 threads", invert=True) == []


def test_subject_excludes_negators_and_numbers() -> None:
    [bound] = numeric_bounds("The p95 response never exceeds 200 ms", invert=False)
    assert bound.subject == {"p95", "respons"}
    assert bound.interval.hi == 200
    assert bound.interval.lo == -math.inf


def test_polarity_and_antonyms() -> None:
    reject = polarity_terms("Rejects rows with negative amounts")
    accept = polarity_terms("Accept rows with negative amounts")
    assert reject == (False, accept[1])
    assert accept[0] is True
    assert polarity_terms("Does not reject negative amounts")[0] is True
    assert polarity_terms("Never logs the raw password") == (False, {"log", "raw", "password"})
    assert "notes" not in polarity_terms("credit notes")[1]


def test_comparison_words_are_not_behaviour_terms() -> None:
    assert (
        polarity_terms("Response time is within 200 ms")[1]
        == polarity_terms("Response time is more than 200 ms")[1]
    )


def test_differ_in_numbers() -> None:
    a = frozenset({"return", "400", "invalid"})
    b = frozenset({"return", "500", "invalid"})
    assert differ_in_numbers(a, b)
    assert not differ_in_numbers(a, frozenset({"return", "invalid"}))


@pytest.mark.parametrize(
    ("value", "unit", "shown"),
    [
        (5e6, "B", "5 MB"),
        (1.5e9, "B", "1.5 GB"),
        (512, "B", "512 B"),
        (2000, "ms", "2000 ms"),
        (50, "%", "50%"),
        (3, " retries", "3 retries"),
    ],
)
def test_quantities_are_readable(value: float, unit: str, shown: str) -> None:
    # Regression: sizes were shown as '5e+06B'.
    assert format_quantity(value, unit) == shown


def test_interval_description() -> None:
    assert Interval(hi=5e6, hi_incl=True).describe("B") == "<= 5 MB"
    assert Interval(lo=1, hi=3).describe(" retries") == "> 1 retries and < 3 retries"
