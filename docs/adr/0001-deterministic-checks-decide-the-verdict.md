# ADR 0001: Deterministic checks decide the verdict

Status: accepted (v0.1.0)

## Context

RubricGuard audits the instruments used to grade AI output. If the auditor itself were
non-deterministic, two runs on the same rubric could disagree, and nobody could tell
whether a changed result came from a rubric change or from the auditor.

## Decision

Every rule that contributes to the verdict is a pure function of the bundle: rules,
regular expressions, arithmetic, and small fixed word lists. No model calls, randomness
or network access. Each finding states its evidence and a confidence level describing
how it was derived.

## Consequences

- Reports are reproducible and diffable; golden tests compare committed reports
  byte for byte.
- Every finding can be explained by pointing at matched text or computed numbers.
- Semantic understanding is limited to what lexical rules can do, so paraphrases are
  missed (see [limitations](../limitations.md)). Optional analysers can add semantic
  suggestions without affecting the verdict ([ADR 0005](0005-advisory-isolation.md)).

## Alternatives considered

- **LLM-based audit.** Better at paraphrase, but non-reproducible, costly, and itself in
  need of evaluation. Rejected as the deciding mechanism; allowed as advisory.
- **NLP library (spaCy etc.).** Better tokenisation and negation scope, but a heavy
  dependency whose model versions change results. Deferred until the lexical rules'
  limits are measured on real rubrics.
