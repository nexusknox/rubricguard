# RubricGuard

[![CI](https://github.com/nexusknox/rubricguard/actions/workflows/ci.yml/badge.svg)](https://github.com/nexusknox/rubricguard/actions/workflows/ci.yml)

**Audits AI evaluation rubrics before they grade anything.** RubricGuard reads a task, its
grading rubric, the reference solution's expected behaviour and (optionally) test
results, and reports where the rubric will mis-grade: requirements nobody checks,
criteria that contradict the task, wording graders will read differently, and points a
non-working solution can collect.

Every check that decides the verdict is deterministic and explains itself. Optional LLM
analysis can add notes but cannot change the verdict.

> Status: v0.1.0, an initial release. 245 tests; lint, format and strict type checks pass
> in GitHub Actions on Ubuntu with Python 3.11, 3.12, 3.13 and 3.14 (first run, on
> `82c335e`). See [limitations](docs/limitations.md).

## Why

A rubric is a measurement instrument. If it is wrong, every grade it produces is wrong,
quietly. Common failure modes:

| Failure | Effect | RubricGuard rules |
|---|---|---|
| A mandatory requirement has no criterion | Incomplete solutions get full marks | RG-ALN-001, RG-FPR-005 |
| "Compiles", "file exists" and "tests pass" add up to the threshold | Non-working solutions pass | RG-FPR-001, RG-FPR-003 |
| A criterion contradicts the task | Correct solutions lose points | RG-CON-001..005 |
| "Handles errors appropriately" | Graders disagree | RG-AMB-001..004, RG-VER-004 |
| The reference solution fails the rubric | Nobody can pass | RG-FNR-001, RG-FNR-002 |

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e .
rubricguard audit examples/superficial-success/bundle.yaml
```

Excerpt of the real output (full report:
[examples/superficial-success/report.md](examples/superficial-success/report.md)):

```text
**Verdict: FAIL** · 1 critical · 2 error · 0 warning · 0 info

### 1. [CRITICAL] RG-FPR-001: A superficial solution can pass
- **Where:** criterion:C1, criterion:C2, criterion:C3, criterion:C4
- **Confidence:** medium
- **Finding:** Surface-level criteria (C1, C2, C3, C4) are worth 70 pts; the pass
  threshold is 70 and no gating criterion checks behaviour.
```

## Input: an audit bundle

```yaml
version: 1
task:
  id: merge-intervals
  title: Merge overlapping intervals
  description: Implement merge_intervals(intervals) ...
  requirements:                       # optional; extracted from the description if absent
    - {id: R1, text: "Merge intervals that overlap or touch"}          # level: must (default)
    - {id: R2, text: "Return results sorted by start", level: should}
  prohibited: ["Modifying the input list"]
rubric:                               # inline, or {markdown: rubric.md}
  id: merge-intervals-v1
  total_points: 100
  pass_threshold: 70
  criteria:
    - id: C1
      text: Returns `[[1,6],[8,10]]` for `[[1,3],[2,6],[8,10]]`
      points: 40
      kind: required                  # required | bonus | penalty
      gating: true                    # failing it fails the submission
      covers: [R1, R2]
      verification: {method: automated, tests: [tests/test_merge.py::test_examples]}
      pass_condition: optional concrete condition for manual grading
reference:                            # optional
  expected_behaviour: Sorts a copy by start and merges in one pass.
  criterion_outcomes: {C1: pass}
  test_results: reference-results.xml # JUnit XML, relative to the bundle
tests:                                # optional
  protected: true                     # solver cannot see or edit these tests
  inventory:
    - {id: tests/test_merge.py::test_examples, covers: [R1, R2]}
```

The formats are defined by Pydantic models and published as JSON Schemas:
[audit-bundle.schema.json](schemas/audit-bundle.schema.json) and
[audit-report.schema.json](schemas/audit-report.schema.json). Malformed input is rejected
with located errors (`rubric.criteria[1].points: Input should be ...`), and Markdown
rubrics report errors by line number.

## Commands

| Command | Purpose | Exit codes |
|---|---|---|
| `rubricguard audit BUNDLE [--format markdown\|json] [-o FILE] [--fail-on critical\|error\|warning\|never]` | Audit a bundle | 0 ok, 1 findings at or above `--fail-on` (default `error`), 2 bad input |
| `rubricguard review BUNDLE --reviews REVIEWS.yaml [--format ...] [-o FILE]` | Apply human review decisions to a fresh audit | 0 approved, 1 changes required or pending, 2 bad input |
| `rubricguard rules` | List all 43 rules | 0 |
| `rubricguard schema [--out DIR]` | Regenerate the JSON Schemas | 0 |

## What it checks

42 deterministic rules in six families, plus one advisory rule. Full list with
explanations: [docs/rules.md](docs/rules.md). How each family works:
[docs/methodology.md](docs/methodology.md).

- **Structure:** links resolve, points add up, the threshold is reachable.
- **Alignment:** every requirement is covered (explicitly or by inferred wording), no
  criterion assesses something the task never asked for, and the description has no
  requirements missing from the requirement list.
- **Ambiguity:** vague terms without a measurable anchor, open-ended lists, "and/or",
  comparisons without a baseline.
- **Contradiction:** incompatible numeric limits (units normalised), and criteria that
  reward what the task forbids or penalise what another criterion rewards (with
  negation and a small antonym list).
- **Verifiability:** each criterion classified as automated, checkable or judgment;
  tests exist, are used, and appear in the reference results.
- **False-positive and false-negative risk:** superficial points ceiling versus the
  threshold, editable tests, unenforced prohibitions, failable mandatory requirements,
  reference failures, over-specified implementation details and exact wording.

Each finding has a **severity** (critical, error, warning, info), a **confidence** (high
= explicit data or arithmetic, medium or low = wording heuristics), evidence, an
explanation, a suggested fix, and a fingerprint for review.

## Human review

```yaml
# reviews.yaml
version: 1
decisions:
  - {fingerprint: 9610fd563b73c6cf, decision: confirmed, reviewer: reviewer-a}
  - {fingerprint: d5c0431057c31fd5, decision: dismissed, reviewer: reviewer-b,
     rationale: "Graders inspect the captured outbox; receiving the email is observable."}
```

A rubric is **approved** only when no critical or error finding is confirmed or
undecided. Dismissing a finding or accepting it as a risk requires a rationale, and
critical findings cannot be accepted. Decisions are applied to a fresh audit; if the
rubric changed and a finding no longer occurs, its decision is reported as stale rather
than reused. Worked example:
[examples/incomplete/review.md](examples/incomplete/review.md).

## Optional advisory analysis

`audit(bundle, results, advisors=[...])` accepts analysers (for example, an LLM
reviewer) that return restricted notes. Those become low-confidence `RG-ADV-001`
findings in a separate section. They are capped at warning, never affect the verdict or
review status, and cannot modify inputs or remove findings. **No real model analyser is
included**; the guarantees are tested with fakes. See
[ADR 0005](docs/adr/0005-advisory-isolation.md).

## Examples

Five bundles with their real reports: [valid](examples/valid/report.md) (no findings),
[incomplete](examples/incomplete/report.md),
[contradictory](examples/contradictory/report.md),
[ambiguous](examples/ambiguous/report.md) and
[superficial-success](examples/superficial-success/report.md). Golden tests fail if an
example stops triggering its expected rules, triggers unexpected ones, or its committed
report goes stale. Details: [examples/README.md](examples/README.md).

## Architecture

```
src/rubricguard/
  bundle.py           input models (Pydantic, frozen); load-time invariants
  loader.py           YAML/JSON loading, path confinement, size cap
  markdown_rubric.py  strict Markdown rubric parser with line-numbered errors
  junit.py            JUnit XML reader (defusedxml)
  requirements.py     explicit or extracted requirements
  coverage.py         requirement-to-criterion coverage
  text.py, signals.py, claims.py   tokenising, stemming, wording signals, polarity, numeric bounds
  rules/              structure, alignment, ambiguity, contradiction, verifiability, risk
  catalog.py          every rule id with its explanation and fix
  engine.py           runs the checks, fixes the verdict, runs advisory analysers
  review.py           review decisions, gating, stale detection
  advisory.py         advisory analyser interface and isolation
  render.py, cli.py   Markdown output and command line
```

Design decisions are recorded as ADRs in [docs/adr](docs/adr). Defects found during
development, with root causes and regression tests, are listed in
[docs/defects.md](docs/defects.md).

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

`mypy` runs in strict mode over `src/`. The test suite covers each rule with positive
and negative cases, the loaders against malformed and unsafe input, the CLI, review
gating, the advisory guard, golden example reports, and documentation-to-code
consistency.

## License

MIT
