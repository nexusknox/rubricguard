from __future__ import annotations

import pytest

from rubricguard.text import containment, overlap, statements, stem, terms


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (["limit", "limits", "limited", "limiting"], "limit"),
        (["lowercase", "lowercases", "lowercased", "lowercasing"], "lowercas"),
        (["store", "stored", "stores", "storing"], "stor"),
        (["retry", "retries"], "retry"),
        (["match", "matches"], "match"),
        (["stop", "stopped", "stopping"], "stop"),
        (["pass", "passes"], "pass"),
        # Regression: "missing" stemmed to "mis" while "miss" stayed "miss".
        (["miss", "missed", "missing"], "miss"),
        (["fill", "filled", "filling"], "fill"),
    ],
)
def test_inflections_share_a_stem(words: list[str], expected: str) -> None:
    assert {stem(w) for w in words} == {expected}


def test_short_words_are_not_mangled() -> None:
    assert stem("is") == "is"
    assert stem("used") == "used"  # stem would be shorter than 3 characters
    assert stem("bus") == "bus"


def test_terms_drop_stopwords_and_keep_numbers() -> None:
    assert terms("The handler must return 404 for missing users") == {
        "handler",
        "return",
        "404",
        "miss",
        "user",
    }
    assert terms("404") != terms("500")


def test_statements_split_bullets_and_sentences() -> None:
    text = "Build a limiter. It must reject bursts!\n- Use Redis\n2) never sleep\n\n  "
    assert statements(text) == [
        "Build a limiter.",
        "It must reject bursts!",
        "Use Redis",
        "never sleep",
    ]


def test_statements_do_not_split_on_decimals_or_abbreviations_in_lowercase() -> None:
    assert statements("Respond within 0.5 s, e.g. for cached reads.") == [
        "Respond within 0.5 s, e.g. for cached reads."
    ]


def test_set_measures_handle_empty_sets() -> None:
    a = frozenset({"x", "y"})
    assert containment(frozenset(), a) == 0.0
    assert overlap(a, frozenset()) == 0.0
    assert containment(frozenset({"x", "z"}), a) == 0.5
    assert overlap(frozenset({"x"}), a) == 1.0
