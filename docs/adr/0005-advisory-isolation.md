# ADR 0005: Isolate optional LLM analysis from objective validation

Status: accepted (v0.1.0)

## Context

An LLM can notice problems that lexical rules miss (paraphrased gaps, domain errors). It
can also be wrong, inconsistent between runs, or manipulated by text inside the rubric.
Its output must never silently replace objective validation.

## Decision

Analysers implement `analyze(bundle, findings) -> Sequence[AdvisoryNote]` and are
isolated structurally rather than by convention:

- `AdvisoryNote` has only `message`, `locations` and `severity_hint`. An analyser cannot
  set a rule ID, source or confidence, and extra fields are rejected.
- Notes become `RG-ADV-001` findings with `source=advisory` and `confidence=low`,
  severity capped at warning, stored in `advisory_findings`.
- The verdict is computed from deterministic findings before any analyser runs.
- Analysers receive the frozen bundle and a tuple of findings, so they cannot modify or
  drop anything.
- Exceptions and malformed output go to `advisory_errors`; the audit always completes.
- Review status ignores advisory findings.

## Consequences

- Turning an LLM on or off can never change a verdict; `tests/test_advisory.py` checks
  each guarantee.
- No real model analyser ships in v0.1.0, so the interface is tested only with fakes.
- Hung analysers are not interrupted; a real analyser must enforce its own timeout.
