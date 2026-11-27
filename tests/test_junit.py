from __future__ import annotations

import pytest

from rubricguard.errors import InputError
from rubricguard.junit import TestStatus, parse_junit

PYTEST_STYLE = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" tests="5">
  <testcase classname="tests.test_rl" name="test_burst" time="0.01"/>
  <testcase classname="tests.test_rl" name="test_refill"><failure>tb</failure></testcase>
  <testcase classname="tests.test_rl" name="test_clock"><error message="boom"/></testcase>
  <testcase classname="tests.test_rl" name="test_redis"><skipped message="no redis"/></testcase>
  <testcase classname="tests.test_other" name="test_burst"/>
</testsuite></testsuites>
"""


def test_statuses_and_lookup_forms() -> None:
    results = parse_junit(PYTEST_STYLE)
    assert results.lookup("tests/test_rl.py::test_burst") is TestStatus.PASSED
    assert results.lookup("tests.test_rl.test_refill") is TestStatus.FAILED
    assert results.lookup("tests.test_rl::test_clock") is TestStatus.ERROR
    assert results.lookup("test_redis") is TestStatus.SKIPPED
    assert results.lookup("tests/test_rl.py::test_missing") is None


def test_bare_name_shared_by_two_classes_is_ambiguous_not_guessed() -> None:
    results = parse_junit(PYTEST_STYLE)
    assert results.lookup("test_burst") is None
    assert results.lookup("tests/test_other.py::test_burst") is TestStatus.PASSED


def test_single_testsuite_root_is_accepted() -> None:
    results = parse_junit('<testsuite><testcase name="t1"/></testsuite>')
    assert results.lookup("t1") is TestStatus.PASSED


@pytest.mark.parametrize(
    ("xml", "message"),
    [
        ("<not-closed", "invalid or unsafe JUnit XML"),
        ("<report/>", "expected <testsuites> or <testsuite>"),
        ("<testsuite><testcase/></testsuite>", "without a name"),
        (
            '<?xml version="1.0"?><!DOCTYPE t [<!ENTITY x "y">]>'
            "<testsuite><testcase name='&x;'/></testsuite>",
            "invalid or unsafe JUnit XML",
        ),
    ],
)
def test_bad_or_unsafe_xml_is_rejected(xml: str, message: str) -> None:
    with pytest.raises(InputError, match=message):
        parse_junit(xml)
