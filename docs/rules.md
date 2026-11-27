# Rule catalog

Generated from `src/rubricguard/catalog.py`; `tests/test_docs.py` fails if the two
drift apart. Severity is decided per finding (see each rule's notes in
[methodology](methodology.md)); explanations below are shown verbatim in reports.

## Structure

### RG-STR-001: Criterion links to an unknown requirement

**Why it matters.** A coverage link that points nowhere makes the requirement look assessed when nothing assesses it, and hides which requirement the author meant.

**Fix.** Fix the requirement id in `covers`, or add the missing requirement to the task.

### RG-STR-002: Required criteria do not add up to total_points

**Why it matters.** Scores are reported against total_points. If the required criteria sum to something else, percentages and the pass threshold mean something other than the author intended.

**Fix.** Make total_points equal the sum of required criteria, or rebalance the criteria.

### RG-STR-003: Pass threshold is unreachable

**Why it matters.** No submission, however good, can reach the threshold, so every submission fails.

**Fix.** Lower pass_threshold to at most the points a perfect submission can earn.

### RG-STR-004: Passing requires bonus points

**Why it matters.** A submission that meets every required criterion still fails; bonus work becomes mandatory without saying so.

**Fix.** Lower pass_threshold to at most total_points, or make the bonus criteria required.

### RG-STR-005: Criterion carries no weight

**Why it matters.** A non-gating criterion worth zero points cannot change any outcome, so graders may spend effort on it while it has no effect.

**Fix.** Give it points, make it gating, or remove it.

### RG-STR-006: Reference outcome for an unknown criterion

**Why it matters.** The reference solution's expected outcomes name a criterion that is not in the rubric, usually a renamed or deleted criterion, so the reference check is incomplete.

**Fix.** Update reference.criterion_outcomes to use the rubric's criterion ids.

### RG-STR-007: Test links to an unknown requirement

**Why it matters.** The test inventory claims coverage of a requirement the task does not define.

**Fix.** Fix the requirement id in the test's `covers` list.

## Alignment

### RG-ALN-001: Mandatory requirement is not assessed

**Why it matters.** Nothing in the rubric checks this requirement, so a submission that ignores it can still earn full marks. This is the most common way rubrics reward incomplete work.

**Fix.** Add a criterion that checks the requirement and link it with `covers`.

### RG-ALN-002: Recommended requirement is not assessed

**Why it matters.** The task asks for this behaviour but the rubric gives no credit for it, so graders and solvers get conflicting signals about whether it matters.

**Fix.** Add a (possibly low-weight) criterion for it, or downgrade it to 'may' in the task.

### RG-ALN-003: Criterion assesses something the task does not ask for

**Why it matters.** A solver following the task cannot know about this criterion, so correct solutions can lose points for it (a false-negative risk).

**Fix.** Link the criterion to the requirement it assesses, add that requirement to the task, or remove the criterion.

### RG-ALN-004: Coverage is only inferred from wording

**Why it matters.** The criterion looks like it assesses this requirement, but the link is a guess from shared words. Explicit links make coverage checkable.

**Fix.** Add the requirement id to the criterion's `covers` list.

### RG-ALN-005: Task states a requirement missing from the requirement list

**Why it matters.** The description contains normative wording that does not correspond to any listed requirement. Requirements outside the list escape coverage analysis entirely.

**Fix.** Add it to task.requirements (or task.prohibited) so it can be traced to a criterion.

### RG-ALN-006: Optional work outweighs mandatory work

**Why it matters.** A criterion for a 'should'/'may' requirement is worth more than a criterion for a 'must' requirement, so the score rewards polish over correctness.

**Fix.** Weight criteria for mandatory requirements at least as high as optional ones.

## Ambiguity

### RG-AMB-001: Vague wording with no measurable condition

**Why it matters.** Words like 'appropriately' or 'clean' mean different things to different graders, so two graders can score the same submission differently, and solvers cannot tell what is expected.

**Fix.** State the observable condition: an input and expected output, a threshold, an error code, or a test. Or add a `pass_condition`.

### RG-AMB-002: Open-ended list

**Why it matters.** 'such as' or 'etc.' leaves it unclear which items are required, so one grader may require all listed items and another only one.

**Fix.** List exactly which items are required, and say whether all or any are needed.

### RG-AMB-003: 'and/or' leaves the requirement undefined

**Why it matters.** Graders must decide whether one or both parts are needed, and will decide differently.

**Fix.** Say 'both X and Y' or 'at least one of X or Y'.

### RG-AMB-004: Comparison without a baseline

**Why it matters.** 'Faster' or 'better' needs something to compare against; without it, any result can be argued to pass or fail.

**Fix.** Name the baseline and the margin, e.g. 'at least 2x faster than the naive version on the provided 10k-row input'.

## Contradiction

### RG-CON-001: Criteria set incompatible numeric limits

**Why it matters.** No submission can satisfy both criteria, so every submission loses points on one of them regardless of quality.

**Fix.** Decide which limit is intended and make both criteria agree.

### RG-CON-002: Criterion's numeric limit conflicts with the task

**Why it matters.** A submission that follows the task fails this criterion, and one that passes the criterion violates the task.

**Fix.** Align the criterion's limit with the task's.

### RG-CON-003: Criteria reward and penalise the same behaviour

**Why it matters.** One criterion wants the behaviour and another wants its absence, so graders must pick which criterion to ignore.

**Fix.** Remove one of the criteria or narrow them so they describe different behaviours.

### RG-CON-004: Criterion opposes the task

**Why it matters.** The rubric rewards something the task forbids, or penalises something the task requires. Solvers who follow the task are marked down.

**Fix.** Rewrite the criterion to match the task, or fix the task if the rubric is right.

### RG-CON-005: Task contradicts itself

**Why it matters.** Two task statements cannot both hold, so any rubric aligned with one will penalise solutions that follow the other.

**Fix.** Resolve the conflict in the task description before grading against it.

## Verifiability

### RG-VER-001: Automated criterion has no tests

**Why it matters.** The criterion claims automated verification but names no test, so in practice someone will grade it by hand, without the rubric saying how.

**Fix.** List the tests that decide this criterion, or change its method to manual and add a pass_condition.

### RG-VER-002: Criterion relies on a test that does not exist

**Why it matters.** The test named by the criterion is not in the test inventory, so the criterion cannot be decided as written (often a renamed or deleted test).

**Fix.** Fix the test id, or add the test to tests.inventory.

### RG-VER-003: Test references cannot be checked

**Why it matters.** Criteria name tests but the bundle has no test inventory, so RubricGuard cannot confirm those tests exist.

**Fix.** Add a tests.inventory listing the tests.

### RG-VER-004: Heavy criterion depends on grader judgement

**Why it matters.** A gating or high-weight criterion with no test and no concrete condition is where graders disagree most, and where that disagreement changes pass/fail outcomes.

**Fix.** Back it with a test, or state an observable pass condition.

### RG-VER-005: Most points depend on grader judgement

**Why it matters.** When most of the score comes from judgement-only criteria, two graders can reach different verdicts on the same submission.

**Fix.** Convert the largest judgement criteria into checkable conditions or tests.

### RG-VER-006: Tests listed on a manual criterion

**Why it matters.** The criterion names tests but its method is manual, so it is unclear whether the tests or the grader decide it.

**Fix.** Set verification.method to automated or hybrid.

### RG-VER-007: Reference results do not include a linked test

**Why it matters.** The reference run does not report this test, so there is no evidence the reference solution passes the criterion that depends on it.

**Fix.** Re-run the test suite against the reference and include every linked test.

### RG-VER-008: Linked test was skipped in the reference run

**Why it matters.** A skipped test proves nothing about the reference solution, and may also be skipped when grading submissions.

**Fix.** Make the test run unconditionally in the grading environment.

### RG-VER-009: Test is not used by any criterion

**Why it matters.** The test runs but no criterion depends on it, so its result cannot affect the grade.

**Fix.** Link it from the criterion it checks, or remove it from the inventory.

## False positive risk

### RG-FPR-001: A superficial solution can pass

**Why it matters.** The points available from surface-level criteria (it compiles, a file exists, tests pass) reach the pass threshold, and no gating criterion checks real behaviour. A solution that does not solve the task can pass.

**Fix.** Make a behaviour-checking criterion gating, or move points from surface criteria to criteria that check outputs for given inputs.

### RG-FPR-002: Large share of points for surface checks

**Why it matters.** A large share of the score rewards things a non-working solution can have, so weak submissions score close to strong ones.

**Fix.** Reduce surface criteria to a small share, or make them gating with 0 points.

### RG-FPR-003: 'Tests pass' with tests the solver can change

**Why it matters.** If the solver can edit or delete the tests, 'tests pass' can be achieved by weakening the tests instead of fixing the code.

**Fix.** Run hidden or locked tests (set tests.protected: true) and link the specific tests.

### RG-FPR-004: Prohibited behaviour is not penalised

**Why it matters.** The task forbids this behaviour, but no criterion checks for it, so a solution that does it loses nothing.

**Fix.** Add a penalty or gating criterion that checks for the prohibited behaviour.

### RG-FPR-005: Mandatory requirements can be failed while passing

**Why it matters.** For these requirements, a submission that fails every criterion covering them still has enough points to pass, so the rubric treats them as optional.

**Fix.** Make a criterion for each such requirement gating, or raise the pass threshold.

### RG-FPR-006: Pass threshold is zero

**Why it matters.** Every submission passes, including an empty one.

**Fix.** Set a pass threshold that requires the core behaviour.

## False negative risk

### RG-FNR-001: Reference solution fails a criterion

**Why it matters.** The reference solution is supposed to be correct. If it fails a criterion, either the criterion penalises correct work or the reference is wrong; both mis-grade submissions.

**Fix.** Check the criterion against the task; fix whichever of the criterion or reference is wrong.

### RG-FNR-002: Reference solution would fail the rubric

**Why it matters.** If the reference solution cannot pass, correct submissions cannot be expected to pass either.

**Fix.** Fix the failing criteria or the threshold until the reference passes.

### RG-FNR-003: Criterion requires an implementation detail the task does not

**Why it matters.** Correct solutions that use a different approach lose points for something the task never asked for.

**Fix.** Assess the behaviour instead of the approach, or state the constraint in the task.

### RG-FNR-004: Exact wording required but not specified by the task

**Why it matters.** Requiring exact text the task never gave fails solutions whose output is correct but worded differently.

**Fix.** Give the exact text in the task, or accept any output with the required meaning.

### RG-FNR-005: Optional requirement assessed as required

**Why it matters.** The task marks this as optional ('may'), but the rubric deducts points (or fails the submission) when it is missing.

**Fix.** Make the criterion a bonus, or make the requirement mandatory in the task.

## Advisory

### RG-ADV-001: Advisory observation (unverified)

**Why it matters.** Produced by an optional analyser such as an LLM. It has not been verified by any deterministic check and never affects the verdict or review status.

**Fix.** Treat it as a prompt for human review, not as evidence.
