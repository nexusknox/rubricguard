# Examples

Five audit bundles, each built to show one kind of rubric defect (or none). Each folder has:

| File | What it is |
|---|---|
| `bundle.yaml` | The input: task, rubric, optional reference and tests. |
| `rubric.md` | (ambiguous only) The rubric in RubricGuard's Markdown format. |
| `reference-results.xml` | (where present) JUnit XML for the reference solution. |
| `expected.yaml` | The rules this example must trigger and must not trigger. |
| `report.md` | The report RubricGuard actually produced for this bundle. |
| `reviews.yaml`, `review.md` | (incomplete only) Illustrative reviewer decisions and the resulting review status. |

| Example | Scenario | Verdict | Main findings |
|---|---|---|---|
| [valid](valid/report.md) | Token-bucket rate limiter; every requirement linked, core behaviour gated by protected tests | pass | none |
| [incomplete](incomplete/report.md) | Password reset; token expiry and account-enumeration rules never assessed | fail | RG-ALN-001, RG-ALN-005, RG-FPR-004 |
| [contradictory](contradictory/report.md) | CSV invoice import; criteria contradict the task and each other | fail | RG-CON-001/002/004, RG-FNR-001/002 |
| [ambiguous](ambiguous/report.md) | Log summariser; criteria graders would read differently | fail | RG-AMB-001..004, RG-VER-005 |
| [superficial-success](superficial-success/report.md) | Merge intervals; a non-working solution can pass | fail | RG-FPR-001, RG-FPR-003 |

Honesty notes:

- The tasks, rubrics and solutions described here are illustrative; they are not taken from a
  real evaluation dataset.
- The `reference-results.xml` files are **hand-written fixtures** in pytest's JUnit format.
  They stand in for a real test run so the examples are self-contained. RubricGuard reads
  test results; it never runs tests itself.
- The `report.md` files are genuine RubricGuard output for these bundles.
  `tests/test_examples.py` fails if a committed report no longer matches what the tool
  produces, or if an example stops triggering (or starts triggering) the rules in its
  `expected.yaml`. Entries in `must_not_fire` match by prefix, so `RG-CON` means "no
  contradiction rule".

Regenerate the reports after changing rules:

```bash
for d in examples/*/; do
  rubricguard audit "$d/bundle.yaml" -o "$d/report.md" --fail-on never
done
rubricguard review examples/incomplete/bundle.yaml \
  --reviews examples/incomplete/reviews.yaml -o examples/incomplete/review.md
```

The review example confirms the two missing-coverage errors (so the status is
`changes_required`), dismisses one warning and accepts another as a risk, each with a
rationale, and leaves one warning unreviewed. Reviewer names and rationales are
illustrative.
