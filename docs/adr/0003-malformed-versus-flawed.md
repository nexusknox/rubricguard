# ADR 0003: Reject malformed input; report flawed rubrics

Status: accepted (v0.1.0)

## Context

Some input problems make analysis meaningless (a duplicated criterion ID makes every
finding about that ID ambiguous). Others are exactly what an auditor should explain (a
`covers` link to a requirement that does not exist).

## Decision

Pydantic models reject malformed input at load time with located errors and exit code 2:
wrong types, unknown fields (to catch typos like `cover:`), duplicate or clashing IDs,
negative or non-finite points, and an unsupported version. Everything else is accepted,
and the rules report it as findings with explanations.

## Consequences

- Rules can assume IDs are unique and numbers are finite.
- Authors get every malformed-field error at once, with a path such as
  `rubric.criteria[1].points`; Markdown rubric errors give line numbers.
- The boundary is a judgement call. For example, a negative point value is rejected
  rather than reported; penalties are expressed with `kind: penalty` instead.
