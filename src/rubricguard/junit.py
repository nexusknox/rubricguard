"""Read JUnit XML test results. RubricGuard reads results; it never executes tests."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from enum import StrEnum
from xml.etree.ElementTree import Element  # type only; parsing uses defusedxml

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from rubricguard.errors import InputError


class TestStatus(StrEnum):
    __test__ = False  # not a pytest test class
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class TestResults:
    """Outcomes keyed by every name a test can reasonably be referred to by."""

    __test__ = False

    by_key: dict[str, TestStatus] = field(default_factory=dict)
    ambiguous: frozenset[str] = frozenset()

    def lookup(self, test_id: str) -> TestStatus | None:
        """Resolve an inventory test id. Accepts ``name``, ``classname.name``,
        ``classname::name`` and pytest node ids (``tests/test_x.py::name``).
        A bare name that matches tests in several classes is ambiguous and returns None."""
        for candidate in _candidates(test_id):
            if candidate in self.ambiguous:
                return None
            if candidate in self.by_key:
                return self.by_key[candidate]
        return None


def _candidates(test_id: str) -> list[str]:
    out = [test_id]
    if "::" in test_id:
        path, _, name = test_id.rpartition("::")
        module = path.removesuffix(".py").replace("/", ".").replace("::", ".")
        out += [f"{module}.{name}", f"{module}::{name}"]
    return out


def _status(case: Element) -> TestStatus:
    tags = {child.tag for child in case}
    if "failure" in tags:
        return TestStatus.FAILED
    if "error" in tags:
        return TestStatus.ERROR
    if "skipped" in tags:
        return TestStatus.SKIPPED
    return TestStatus.PASSED


def parse_junit(xml_text: str, source: str = "<junit>") -> TestResults:
    try:
        root = ElementTree.fromstring(xml_text)
    except (ElementTree.ParseError, DefusedXmlException) as exc:
        raise InputError(source, [f"invalid or unsafe JUnit XML: {exc}"]) from exc
    if root.tag not in {"testsuites", "testsuite"}:
        raise InputError(source, [f"expected <testsuites> or <testsuite>, found <{root.tag}>"])

    full: dict[str, TestStatus] = {}
    by_name: defaultdict[str, set[str]] = defaultdict(set)
    name_status: dict[str, TestStatus] = {}
    for case in root.iter("testcase"):
        name = case.get("name")
        if not name:
            raise InputError(source, ["<testcase> without a name attribute"])
        classname = case.get("classname", "")
        status = _status(case)
        if classname:
            full[f"{classname}.{name}"] = status
            full[f"{classname}::{name}"] = status
        by_name[name].add(classname)
        name_status[name] = status

    ambiguous = {n for n, classes in by_name.items() if len(classes) > 1}
    by_key = dict(full)
    for name, status in name_status.items():
        if name not in ambiguous:
            by_key.setdefault(name, status)
    return TestResults(by_key=by_key, ambiguous=frozenset(ambiguous))
