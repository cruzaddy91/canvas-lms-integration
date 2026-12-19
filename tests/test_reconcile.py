import pytest

from canvas_archive.reconcile import (
    DEGRADED,
    EMPTY,
    FAILED,
    OK,
    PARTIAL,
    SourceReport,
    reconcile,
    verdict,
)


def src(expected, delivered, **kw):
    return SourceReport("s", expected=expected, delivered=delivered, **kw)


@pytest.mark.parametrize(
    ("expected", "delivered", "status"),
    [(["a", "b"], ["a", "b"], OK), (["a", "b"], ["a"], PARTIAL), (["a"], [], EMPTY), ([], [], EMPTY)],
)
def test_source_status(expected, delivered, status):
    assert src(expected, delivered).status == status


def test_every_file_written_but_outside_site_empty_is_a_failed_run():
    """The original incident: 33 files on disk, 0 pages from the course site, check passed."""
    names = [f"hw{n}" for n in range(33)]
    assert verdict([src(names, names), src(names, [])]) == FAILED


def test_optional_source_degrades_instead_of_failing():
    assert verdict([src(["a"], ["a"]), src(["a"], [], required=False)]) == DEGRADED


def test_partial_source_degrades_and_names_what_is_missing():
    report = src(["a", "b"], ["a"])
    assert verdict([report]) == DEGRADED
    assert "missing b" in reconcile([report])[0]


def test_no_sources_is_a_failure_not_a_pass():
    assert verdict([]) == FAILED


def test_duplicate_names_are_counted_not_collapsed():
    assert src(["Quiz", "Quiz"], ["Quiz"]).missing == ["Quiz"]


def test_long_missing_list_is_truncated():
    assert "and 2 more" in reconcile([src([str(n) for n in range(7)], [])])[0]
