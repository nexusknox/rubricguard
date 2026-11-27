"""Errors raised while reading audit inputs. Each carries located, human-readable messages."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from pydantic import ValidationError

_UNION_TAGS = {"inline", "file"}


class InputError(Exception):
    """Input could not be read or is malformed. ``problems`` lists each located issue."""

    def __init__(self, source: str, problems: Sequence[str]) -> None:
        self.source = source
        self.problems = list(problems)
        super().__init__(f"{source}: " + "; ".join(self.problems))


def format_location(loc: Iterable[int | str]) -> str:
    out = ""
    for part in loc:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += f".{part}" if out else part
    return out or "<root>"


def validation_problems(exc: ValidationError) -> list[str]:
    problems = []
    for err in exc.errors():
        # Tagged-union branches add their tag to the location; it only adds noise.
        loc = [p for p in err["loc"] if p not in _UNION_TAGS]
        problems.append(f"{format_location(loc)}: {err['msg']}")
    return problems
