"""The rule catalog: one entry per rule id, with the explanation shown in reports.

Keeping explanations here (rather than inline in each check) means every finding
for a rule explains itself the same way, and the docs can be checked against
this single list.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from rubricguard.findings import Category, Confidence, Finding, Severity


@dataclass(frozen=True)
class Rule:
    id: str
    category: Category
    title: str
    explanation: str
    suggestion: str

    def finding(
        self,
        *,
        severity: Severity,
        confidence: Confidence,
        message: str,
        locations: Iterable[str] = (),
        evidence: Iterable[str] = (),
        suggestion: str | None = None,
    ) -> Finding:
        return Finding(
            rule_id=self.id,
            category=self.category,
            severity=severity,
            confidence=confidence,
            title=self.title,
            message=message,
            explanation=self.explanation,
            suggestion=suggestion or self.suggestion,
            locations=tuple(locations),
            evidence=tuple(evidence),
        )


RULES: dict[str, Rule] = {}


def _rule(id: str, category: Category, title: str, explanation: str, suggestion: str) -> Rule:
    if id in RULES:
        raise ValueError(f"duplicate rule id {id}")
    RULES[id] = Rule(id, category, title, explanation, suggestion)
    return RULES[id]


S = Category.STRUCTURE

STR_DANGLING_COVERS = _rule(
    "RG-STR-001",
    S,
    "Criterion links to an unknown requirement",
    "A coverage link that points nowhere makes the requirement look assessed when "
    "nothing assesses it, and hides which requirement the author meant.",
    "Fix the requirement id in `covers`, or add the missing requirement to the task.",
)
STR_POINTS_SUM = _rule(
    "RG-STR-002",
    S,
    "Required criteria do not add up to total_points",
    "Scores are reported against total_points. If the required criteria sum to something "
    "else, percentages and the pass threshold mean something other than the author intended.",
    "Make total_points equal the sum of required criteria, or rebalance the criteria.",
)
STR_UNPASSABLE = _rule(
    "RG-STR-003",
    S,
    "Pass threshold is unreachable",
    "No submission, however good, can reach the threshold, so every submission fails.",
    "Lower pass_threshold to at most the points a perfect submission can earn.",
)
STR_THRESHOLD_NEEDS_BONUS = _rule(
    "RG-STR-004",
    S,
    "Passing requires bonus points",
    "A submission that meets every required criterion still fails; bonus work becomes "
    "mandatory without saying so.",
    "Lower pass_threshold to at most total_points, or make the bonus criteria required.",
)
STR_ZERO_POINTS = _rule(
    "RG-STR-005",
    S,
    "Criterion carries no weight",
    "A non-gating criterion worth zero points cannot change any outcome, so graders may "
    "spend effort on it while it has no effect.",
    "Give it points, make it gating, or remove it.",
)
STR_UNKNOWN_OUTCOME = _rule(
    "RG-STR-006",
    S,
    "Reference outcome for an unknown criterion",
    "The reference solution's expected outcomes name a criterion that is not in the rubric, "
    "usually a renamed or deleted criterion, so the reference check is incomplete.",
    "Update reference.criterion_outcomes to use the rubric's criterion ids.",
)
STR_TEST_UNKNOWN_REQUIREMENT = _rule(
    "RG-STR-007",
    S,
    "Test links to an unknown requirement",
    "The test inventory claims coverage of a requirement the task does not define.",
    "Fix the requirement id in the test's `covers` list.",
)


A = Category.ALIGNMENT

ALN_UNCOVERED_MUST = _rule(
    "RG-ALN-001",
    A,
    "Mandatory requirement is not assessed",
    "Nothing in the rubric checks this requirement, so a submission that ignores it can "
    "still earn full marks. This is the most common way rubrics reward incomplete work.",
    "Add a criterion that checks the requirement and link it with `covers`.",
)
ALN_UNCOVERED_SHOULD = _rule(
    "RG-ALN-002",
    A,
    "Recommended requirement is not assessed",
    "The task asks for this behaviour but the rubric gives no credit for it, so graders "
    "and solvers get conflicting signals about whether it matters.",
    "Add a (possibly low-weight) criterion for it, or downgrade it to 'may' in the task.",
)
ALN_ORPHAN_CRITERION = _rule(
    "RG-ALN-003",
    A,
    "Criterion assesses something the task does not ask for",
    "A solver following the task cannot know about this criterion, so correct solutions "
    "can lose points for it (a false-negative risk).",
    "Link the criterion to the requirement it assesses, add that requirement to the task, "
    "or remove the criterion.",
)
ALN_INFERRED_ONLY = _rule(
    "RG-ALN-004",
    A,
    "Coverage is only inferred from wording",
    "The criterion looks like it assesses this requirement, but the link is a guess from "
    "shared words. Explicit links make coverage checkable.",
    "Add the requirement id to the criterion's `covers` list.",
)
ALN_UNLISTED_STATEMENT = _rule(
    "RG-ALN-005",
    A,
    "Task states a requirement missing from the requirement list",
    "The description contains normative wording that does not correspond to any listed "
    "requirement. Requirements outside the list escape coverage analysis entirely.",
    "Add it to task.requirements (or task.prohibited) so it can be traced to a criterion.",
)
ALN_WEIGHT_INVERSION = _rule(
    "RG-ALN-006",
    A,
    "Optional work outweighs mandatory work",
    "A criterion for a 'should'/'may' requirement is worth more than a criterion for a "
    "'must' requirement, so the score rewards polish over correctness.",
    "Weight criteria for mandatory requirements at least as high as optional ones.",
)


AM = Category.AMBIGUITY

AMB_VAGUE = _rule(
    "RG-AMB-001",
    AM,
    "Vague wording with no measurable condition",
    "Words like 'appropriately' or 'clean' mean different things to different graders, so "
    "two graders can score the same submission differently, and solvers cannot tell what is "
    "expected.",
    "State the observable condition: an input and expected output, a threshold, an error "
    "code, or a test. Or add a `pass_condition`.",
)
AMB_OPEN_LIST = _rule(
    "RG-AMB-002",
    AM,
    "Open-ended list",
    "'such as' or 'etc.' leaves it unclear which items are required, so one grader may "
    "require all listed items and another only one.",
    "List exactly which items are required, and say whether all or any are needed.",
)
AMB_AND_OR = _rule(
    "RG-AMB-003",
    AM,
    "'and/or' leaves the requirement undefined",
    "Graders must decide whether one or both parts are needed, and will decide differently.",
    "Say 'both X and Y' or 'at least one of X or Y'.",
)
AMB_COMPARATIVE = _rule(
    "RG-AMB-004",
    AM,
    "Comparison without a baseline",
    "'Faster' or 'better' needs something to compare against; without it, any result can be "
    "argued to pass or fail.",
    "Name the baseline and the margin, e.g. 'at least 2x faster than the naive version on "
    "the provided 10k-row input'.",
)


CO = Category.CONTRADICTION

CON_CRITERIA_BOUNDS = _rule(
    "RG-CON-001",
    CO,
    "Criteria set incompatible numeric limits",
    "No submission can satisfy both criteria, so every submission loses points on one of "
    "them regardless of quality.",
    "Decide which limit is intended and make both criteria agree.",
)
CON_TASK_BOUNDS = _rule(
    "RG-CON-002",
    CO,
    "Criterion's numeric limit conflicts with the task",
    "A submission that follows the task fails this criterion, and one that passes the "
    "criterion violates the task.",
    "Align the criterion's limit with the task's.",
)
CON_CRITERIA_POLARITY = _rule(
    "RG-CON-003",
    CO,
    "Criteria reward and penalise the same behaviour",
    "One criterion wants the behaviour and another wants its absence, so graders must pick "
    "which criterion to ignore.",
    "Remove one of the criteria or narrow them so they describe different behaviours.",
)
CON_TASK_POLARITY = _rule(
    "RG-CON-004",
    CO,
    "Criterion opposes the task",
    "The rubric rewards something the task forbids, or penalises something the task "
    "requires. Solvers who follow the task are marked down.",
    "Rewrite the criterion to match the task, or fix the task if the rubric is right.",
)
CON_TASK_SELF = _rule(
    "RG-CON-005",
    CO,
    "Task contradicts itself",
    "Two task statements cannot both hold, so any rubric aligned with one will penalise "
    "solutions that follow the other.",
    "Resolve the conflict in the task description before grading against it.",
)


V = Category.VERIFIABILITY

VER_NO_TESTS = _rule(
    "RG-VER-001",
    V,
    "Automated criterion has no tests",
    "The criterion claims automated verification but names no test, so in practice someone "
    "will grade it by hand, without the rubric saying how.",
    "List the tests that decide this criterion, or change its method to manual and add a "
    "pass_condition.",
)
VER_UNKNOWN_TEST = _rule(
    "RG-VER-002",
    V,
    "Criterion relies on a test that does not exist",
    "The test named by the criterion is not in the test inventory, so the criterion cannot be "
    "decided as written (often a renamed or deleted test).",
    "Fix the test id, or add the test to tests.inventory.",
)
VER_NO_INVENTORY = _rule(
    "RG-VER-003",
    V,
    "Test references cannot be checked",
    "Criteria name tests but the bundle has no test inventory, so RubricGuard cannot confirm "
    "those tests exist.",
    "Add a tests.inventory listing the tests.",
)
VER_HEAVY_JUDGMENT = _rule(
    "RG-VER-004",
    V,
    "Heavy criterion depends on grader judgement",
    "A gating or high-weight criterion with no test and no concrete condition is where "
    "graders disagree most, and where that disagreement changes pass/fail outcomes.",
    "Back it with a test, or state an observable pass condition.",
)
VER_JUDGMENT_SHARE = _rule(
    "RG-VER-005",
    V,
    "Most points depend on grader judgement",
    "When most of the score comes from judgement-only criteria, two graders can reach "
    "different verdicts on the same submission.",
    "Convert the largest judgement criteria into checkable conditions or tests.",
)
VER_METHOD_MISMATCH = _rule(
    "RG-VER-006",
    V,
    "Tests listed on a manual criterion",
    "The criterion names tests but its method is manual, so it is unclear whether the tests "
    "or the grader decide it.",
    "Set verification.method to automated or hybrid.",
)
VER_NOT_IN_RESULTS = _rule(
    "RG-VER-007",
    V,
    "Reference results do not include a linked test",
    "The reference run does not report this test, so there is no evidence the reference "
    "solution passes the criterion that depends on it.",
    "Re-run the test suite against the reference and include every linked test.",
)
VER_SKIPPED = _rule(
    "RG-VER-008",
    V,
    "Linked test was skipped in the reference run",
    "A skipped test proves nothing about the reference solution, and may also be skipped "
    "when grading submissions.",
    "Make the test run unconditionally in the grading environment.",
)
VER_UNUSED_TEST = _rule(
    "RG-VER-009",
    V,
    "Test is not used by any criterion",
    "The test runs but no criterion depends on it, so its result cannot affect the grade.",
    "Link it from the criterion it checks, or remove it from the inventory.",
)


FP = Category.FALSE_POSITIVE_RISK

FPR_SUPERFICIAL_PASS = _rule(
    "RG-FPR-001",
    FP,
    "A superficial solution can pass",
    "The points available from surface-level criteria (it compiles, a file exists, tests "
    "pass) reach the pass threshold, and no gating criterion checks real behaviour. A "
    "solution that does not solve the task can pass.",
    "Make a behaviour-checking criterion gating, or move points from surface criteria to "
    "criteria that check outputs for given inputs.",
)
FPR_SUPERFICIAL_SHARE = _rule(
    "RG-FPR-002",
    FP,
    "Large share of points for surface checks",
    "A large share of the score rewards things a non-working solution can have, so weak "
    "submissions score close to strong ones.",
    "Reduce surface criteria to a small share, or make them gating with 0 points.",
)
FPR_EDITABLE_TESTS = _rule(
    "RG-FPR-003",
    FP,
    "'Tests pass' with tests the solver can change",
    "If the solver can edit or delete the tests, 'tests pass' can be achieved by weakening "
    "the tests instead of fixing the code.",
    "Run hidden or locked tests (set tests.protected: true) and link the specific tests.",
)
FPR_UNPUNISHED_PROHIBITION = _rule(
    "RG-FPR-004",
    FP,
    "Prohibited behaviour is not penalised",
    "The task forbids this behaviour, but no criterion checks for it, so a solution that "
    "does it loses nothing.",
    "Add a penalty or gating criterion that checks for the prohibited behaviour.",
)
FPR_MUST_NOT_GATING = _rule(
    "RG-FPR-005",
    FP,
    "Mandatory requirements can be failed while passing",
    "For these requirements, a submission that fails every criterion covering them still "
    "has enough points to pass, so the rubric treats them as optional.",
    "Make a criterion for each such requirement gating, or raise the pass threshold.",
)
FPR_ZERO_THRESHOLD = _rule(
    "RG-FPR-006",
    FP,
    "Pass threshold is zero",
    "Every submission passes, including an empty one.",
    "Set a pass threshold that requires the core behaviour.",
)

FN = Category.FALSE_NEGATIVE_RISK

FNR_REFERENCE_FAILS = _rule(
    "RG-FNR-001",
    FN,
    "Reference solution fails a criterion",
    "The reference solution is supposed to be correct. If it fails a criterion, either the "
    "criterion penalises correct work or the reference is wrong; both mis-grade submissions.",
    "Check the criterion against the task; fix whichever of the criterion or reference is wrong.",
)
FNR_REFERENCE_FAILS_RUBRIC = _rule(
    "RG-FNR-002",
    FN,
    "Reference solution would fail the rubric",
    "If the reference solution cannot pass, correct submissions cannot be expected to pass either.",
    "Fix the failing criteria or the threshold until the reference passes.",
)
FNR_IMPLEMENTATION_DETAIL = _rule(
    "RG-FNR-003",
    FN,
    "Criterion requires an implementation detail the task does not",
    "Correct solutions that use a different approach lose points for something the task "
    "never asked for.",
    "Assess the behaviour instead of the approach, or state the constraint in the task.",
)
FNR_EXACT_WORDING = _rule(
    "RG-FNR-004",
    FN,
    "Exact wording required but not specified by the task",
    "Requiring exact text the task never gave fails solutions whose output is correct but "
    "worded differently.",
    "Give the exact text in the task, or accept any output with the required meaning.",
)
FNR_OPTIONAL_REQUIRED = _rule(
    "RG-FNR-005",
    FN,
    "Optional requirement assessed as required",
    "The task marks this as optional ('may'), but the rubric deducts points (or fails the "
    "submission) when it is missing.",
    "Make the criterion a bonus, or make the requirement mandatory in the task.",
)


ADV_NOTE = _rule(
    "RG-ADV-001",
    Category.ADVISORY,
    "Advisory observation (unverified)",
    "Produced by an optional analyser such as an LLM. It has not been verified by any "
    "deterministic check and never affects the verdict or review status.",
    "Treat it as a prompt for human review, not as evidence.",
)
