# ADR 0004: Files and a command line; no database or HTTP API in v0.1.0

Status: accepted (v0.1.0)

## Context

The portfolio's default stack includes FastAPI and PostgreSQL. RubricGuard audits one
bundle at a time, and its outputs (reports, review files) are naturally files that
belong in version control next to the rubric.

## Decision

Ship a command-line tool only. Inputs and outputs are YAML, JSON and Markdown files.
JSON Schemas for the bundle and report formats are published in `schemas/` for other
tools to integrate with.

## Consequences

- Nothing to deploy or secure beyond file parsing; reviews are diffable in pull
  requests.
- No multi-user review workflow, history or authentication of reviewers.
- An HTTP API (for annotation platforms to call) is a reasonable future addition. The
  engine is a pure function, `audit(bundle, results) -> AuditReport`, so a thin API can
  wrap it without changes.
