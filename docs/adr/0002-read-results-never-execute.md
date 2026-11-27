# ADR 0002: Read test results; never execute code

Status: accepted (v0.1.0)

## Context

Checking a rubric against a reference solution is more valuable with real test outcomes.
Running reference or test code inside the auditor would mean executing untrusted code in
the main application process.

## Decision

RubricGuard consumes JUnit XML produced elsewhere (for example, by a sandboxed runner
such as SWE TaskForge). It parses the XML with `defusedxml` to block entity-expansion
and external-entity attacks, caps input size at 1 MB, and requires referenced files to
be inside the bundle's directory.

## Consequences

- No code execution and no sandbox to maintain in this project.
- The audit is only as good as the supplied results. RubricGuard cannot tell whether a
  test checks what its criterion claims.
- Missing, skipped and ambiguous results are reported rather than guessed (RG-VER-007,
  RG-VER-008; a test name that matches several classes resolves to "no result").
