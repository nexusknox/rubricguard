# Methodology

RubricGuard audits a rubric *before* it is used to grade anything. It answers one
question: **will this rubric give the right grade to good and bad submissions, and will
two graders agree?** It does that by analysing four inputs together: the task, the
rubric, the reference solution (or expected behaviour), and optional automated tests.

## Principles

1. **Deterministic first.** Every check that decides the verdict is a pure function of
   the inputs: no model calls, no randomness, no network. The same bundle always yields
   the same report, byte for byte (the golden tests depend on this).
2. **Explainable.** Every finding carries the rule that produced it, the location, the
   evidence (matched text or computed numbers), why it matters, and a suggested fix.
3. **Honest about certainty.** Severity says how much damage a defect does; confidence
   says how the finding was derived. The two are independent: a heuristic can find a
   critical problem with medium confidence.
4. **Read, never execute.** RubricGuard reads test *results* (JUnit XML); it never runs
   solution or test code. See [ADR 0002](adr/0002-read-results-never-execute.md).
5. **Advisory analysis is additive only.** Optional analysers (such as an LLM) can add
   observations but cannot change, remove or outvote deterministic findings. See
   [ADR 0005](adr/0005-advisory-isolation.md).

## Pipeline

```
bundle.yaml ──► loader ──► AuditBundle (validated, frozen)
  (+ rubric.md, results.xml)        │
                                    ▼
                         AuditContext (requirements resolved, coverage computed)
                                    │
     structure ─ alignment ─ ambiguity ─ contradiction ─ verifiability ─ risk
                                    │
                       deterministic findings ──► verdict (fixed here)
                                    │
                       optional advisory analysers ──► advisory findings
                                    │
                    AuditReport (JSON, schema'd) ──► Markdown ──► human review
```

**Malformed versus flawed.** Malformed input (duplicate IDs, negative points, unknown
fields, invalid YAML, a referenced file outside the bundle's directory) stops the audit
with located errors and exit code 2. A rubric that is well-formed but *flawed* (a
`covers` link to a requirement that does not exist, points that do not add up) is
accepted and reported as a finding, because explaining flaws is the tool's job. See
[ADR 0003](adr/0003-malformed-versus-flawed.md).

## Severity and confidence

| Severity | Meaning | Effect on verdict |
|---|---|---|
| critical | The rubric cannot do its job: unpassable, or passable without solving the task | fail |
| error | Will mis-grade some submissions | fail |
| warning | Likely problem that needs a human decision | needs_review |
| info | Context; never blocks | none |

| Confidence | How the finding was derived |
|---|---|
| high | Explicit data or arithmetic (links, points, test results). A false alarm means the input itself is wrong. |
| medium | A pattern or word-matching heuristic that is usually right. |
| low | A weak signal (for example, partial word overlap). Expect false alarms. |

Where a heuristic's certainty changes with context, so does the confidence. For example,
an unassessed requirement is reported with high confidence when every criterion
declares what it covers, and medium confidence when some criteria are unlinked (a
paraphrase might cover the requirement).

## How each category works

### Structure (RG-STR)

Arithmetic and reference checks: links resolve, required criteria sum to
`total_points`, the pass threshold is reachable (with and without bonus points), and
reference outcomes name real criteria. All high confidence.

### Alignment (RG-ALN): task-to-criterion coverage and missing requirements

1. **Requirements** come from `task.requirements`. If none are listed, they are
   extracted from the description: one statement per bullet or sentence, kept if it uses
   normative wording (`must`, `shall`, `should`, `may`, `never`, `do not`, …). Extracted
   requirements get IDs `X1, X2, …`, and findings about them are downgraded one severity
   level, because extraction is a heuristic.
2. **Coverage** is explicit when a criterion lists the requirement in `covers`. A
   criterion with *no* `covers` list may be inferred to cover a requirement if it
   mentions at least half of the requirement's content words (stemmed, stopwords
   removed; at least two shared words, or one if the requirement has only one). A
   criterion with explicit links is never inferred to cover anything else.
3. Rules report unassessed `must` and `should` requirements, criteria that assess
   nothing in the task (orphans), coverage that is only inferred, normative statements
   in the description that are missing from the structured list, and criteria for
   optional requirements that outweigh criteria for mandatory ones.

### Ambiguity (RG-AMB)

A criterion's text and `pass_condition` are scanned for vague terms ("appropriately",
"clean", "user-friendly", "best practices", …), open-ended lists ("such as", "etc."),
"and/or", and comparisons without a baseline ("faster"). Vague terms and comparatives
are only reported when the criterion has **no measurable anchor**: a literal in
backticks or quotes, a number, a code identifier (`snake_case`, `camelCase`, `name()`),
an HTTP verb, or a linked test. Vagueness on a gating criterion, or one worth at least
25% of `total_points`, is escalated to an error.

### Contradiction (RG-CON)

Each requirement, prohibition and criterion is normalised into a *claim*:

- **Polarity:** whether the statement wants the behaviour. Negators (`not`, `never`,
  `without`, …) and a small antonym list (`reject`/`accept`, `deny`/`allow`,
  `exclude`/`include`, …) flip polarity. Penalty criteria and prohibitions want the
  behaviour's absence.
- **Behaviour terms:** stemmed content words, without comparison words such as
  "within" or "more".
- **Numeric bounds:** a comparator, a number and a unit (`at most 5 MB`,
  `within 200 ms`, `at least 10 requests per second`). Values are converted to base
  units (ms, bytes). Rates keep their "per" unit as part of the dimension. A preceding
  negator, or a penalty/prohibition, inverts the bound.

Two claims conflict **numerically** when they share a dimension and at least one subject
word, and their intervals do not intersect. They conflict **in polarity** when they want
opposite things, share at least two terms, and the smaller term set is at least 80%
contained in the other. A strong match (one set inside the other) is an error with
medium confidence; a weaker one is a warning with low confidence. Two guards prevent
common false alarms: statements whose terms differ in their numbers ("returns 400" vs
"returns 500") are different behaviours, and two statements that both carry numeric
bounds are compared only by those bounds.

### Verifiability (RG-VER)

Each criterion is profiled as **automated** (a non-manual method with tests that exist
in the inventory), **checkable** (has a measurable anchor), or **judgment** (neither).
Rules check that automated criteria really have tests, that those tests exist and
appear (not skipped) in the reference results, that heavy criteria are not
judgement-only, and that judgement does not decide more than half the points.

### False-positive risk (RG-FPR): can a bad solution pass?

- **Superficial points ceiling.** Criteria are *superficial* when they match surface
  patterns ("compiles", "runs without errors", "function X is defined", "includes
  docstrings", "imports X", "all tests pass" with unprotected tests) and do **not** also
  pin down a behaviour (an output verb followed by a literal or number). If the
  superficial points reach the pass threshold and no non-superficial gating criterion
  exists, a non-working solution can pass: **critical**.
- "Tests pass" when `tests.protected` is false (the solver may edit the tests).
- A prohibition that no penalty or absence criterion enforces.
- A `must` requirement whose covering criteria can all be failed while the remaining
  points still reach the threshold (and none of them is gating).
- A pass threshold of zero.

### False-negative risk (RG-FNR): can a good solution fail?

- The reference solution fails a required criterion or triggers a penalty, either as
  declared in `reference.criterion_outcomes` or from failed or errored linked tests in
  its JUnit results. A reference is not expected to earn bonus points.
- The reference's best possible score is below the threshold, or it fails a gating
  criterion: **critical**.
- Criteria requiring implementation details (loops, recursion, specific libraries,
  helper names, "in a single function") that the task never mentions.
- Exact wording required when the task does not contain that text.
- Required criteria that only cover optional (`may`) requirements.

## Human review

Findings have a 16-hex-digit fingerprint derived from the rule, the locations and the
evidence. Reviewers record `confirmed`, `dismissed` or `accepted_risk` against a
fingerprint. Dismissing or accepting a finding requires a rationale, and critical
findings cannot be accepted as a risk. `rubricguard review` applies the decisions to a
fresh audit:

- **approved:** no critical or error finding is confirmed or undecided;
- **changes_required:** at least one critical or error finding was confirmed;
- **pending_review:** at least one critical or error finding has no valid decision.

Because the fingerprint includes the evidence, a decision does not silently carry over
when the rubric changes. It is reported as *stale* instead.

## Tunable thresholds

| Constant | Value | Used for |
|---|---|---|
| `coverage.INFERRED_THRESHOLD` | 0.5 | Share of a requirement's terms needed to infer coverage |
| `rules.ambiguity.HEAVY_SHARE` | 0.25 | Share of total points that makes a criterion "heavy" |
| `rules.alignment.STATEMENT_MATCH` | 0.5 | Matching description statements to listed requirements |
| `rules.contradiction.POLARITY_MATCH` | 0.8 | Term overlap for "same behaviour" |
| `rules.verifiability.JUDGMENT_SHARE_LIMIT` | 0.5 | Judgement-only share of points before warning |
| `rules.risk.SUPERFICIAL_SHARE_LIMIT` | 0.3 | Superficial share of points before warning |
| `rules.risk.PROHIBITION_MATCH` | 0.5 | Matching a penalty to a prohibition |

These values were chosen by reasoning about the examples and the unit-test cases, not
fitted to a labelled dataset. See [limitations](limitations.md).
