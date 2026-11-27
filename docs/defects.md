# Defects found during development

Real defects found while building v0.1.0, with root cause, fix and regression test.
Listed in the order they were found. "Caught by" says what exposed each one.

| # | Defect | Root cause | Fix | Caught by | Regression test |
|---|---|---|---|---|---|
| 1 | "missing" stemmed to `mis` while "miss" stayed `miss`, so they did not match | After removing `-ing`, the stemmer collapsed every double final consonant, including `ss` | Exempt l, s and z from the collapse, as the Porter stemmer does | New unit test, before the alignment feature was committed | `test_text.py::test_inflections_share_a_stem` (`miss`, `fill` cases) |
| 2 | Vague wording was hidden by apostrophes: "the user's input … doesn't crash" counted as having a quoted literal | The single-quote literal pattern spanned from one apostrophe to the next | Single quotes count as a literal only around a single token | Code review while writing the ambiguity tests; the old pattern was then shown to produce the false literal | `test_ambiguity_rules.py::test_apostrophes_are_not_mistaken_for_literals` |
| 3 | "at least 0.5 s" produced no numeric bound | The unit `s` was also on the filler-word list used to reject words like "and" as units | Check known units before the filler list | Unit tests for numeric bounds | `test_claims.py::test_numeric_bounds` (0.5 s), `test_inversion_for_penalties_and_prohibitions` (2 s) |
| 4 | A criterion "response time is within 200 ms" and a penalty "response time is more than 200 ms" (which agree) would be reported as contradictory | Polarity comparison included comparison words and numbers, so the statements looked identical with opposite polarity | Exclude comparison words from behaviour terms; compare two bounded statements only by their bounds | Tracing a planned test case before writing it | `test_contradiction_rules.py::test_compatible_or_unrelated_limits_are_not_flagged` |
| 5 | RG-FPR-004 missed an unpenalised prohibition in the password-reset example | A criterion that *rewards* "a registered address receives an email" shared enough nouns with the prohibition to count as enforcing it | Only penalty criteria or criteria requiring the behaviour's absence can enforce a prohibition | The `incomplete` example | `test_risk_rules.py::test_rewarding_criterion_with_shared_nouns_does_not_enforce_a_prohibition` (fails without the fix) |
| 6 | Sizes shown as `5e+06B` in contradiction messages | Values stored in bytes were printed with `:g` | Show sizes in the largest whole unit | The `contradictory` example's report | `test_claims.py::test_quantities_are_readable` |
| 7 | An analyser attempting to modify the frozen bundle was reported as "malformed output" | Pydantic's frozen-instance error is a `ValidationError`, which the output-validation handler also caught | Call the analyser and validate its output in separate `try` blocks | `test_advisory.py` | `test_advisory.py::test_advisors_cannot_mutate_the_bundle_or_drop_findings` |

One input problem is also worth recording: the first `valid` example's JUnit fixture was
invalid XML because a comment contained `--`. RubricGuard rejected it correctly, with a
line and column, and the fixture was corrected.
