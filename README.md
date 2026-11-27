# RubricGuard

Audits AI evaluation rubrics for completeness, consistency, ambiguity, verifiability and
gaming risk, using deterministic, explainable checks.

Status: under active development (v0.1.0). Documentation is added feature by feature.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

License: MIT.
