"""The Canvas source must be able to fail, not just the course site."""

from types import SimpleNamespace

import pytest

from canvas_archive.extractors import canvas_only
from canvas_archive.reconcile import DEGRADED, FAILED, OK, verdict


def course(*descriptions):
    items = [
        SimpleNamespace(id=i, name=f"Homework {i}", description=d, assignment_group_id=1)
        for i, d in enumerate(descriptions, 1)
    ]
    return SimpleNamespace(
        id=1,
        get_assignment_groups=lambda: [SimpleNamespace(id=1, name="Homework")],
        get_assignments=lambda: items,
    )


def run(tmp_path, c, profile=None):
    return canvas_only.CanvasOnlyExtractor().extract(c, profile or {}, tmp_path).sources


@pytest.fixture
def failing_second_download(monkeypatch):
    def fake(**kw):
        return (0, "", 0, 1 if kw["assignment_id"] == 2 else 0)

    monkeypatch.setattr(canvas_only, "_stage_download_canvas_files", fake)


def test_failed_attachment_is_reported_missing(tmp_path, failing_second_download):
    sources = run(tmp_path, course("<p>one</p>", "<p>two</p>"))
    assert sources[0].missing == ["Homework 2"]
    assert verdict(sources) == DEGRADED


def test_course_with_no_content_at_all_fails(tmp_path):
    assert verdict(run(tmp_path, course("", ""))) == FAILED


def test_one_blank_description_is_normal(tmp_path):
    sources = run(tmp_path, course("<p>one</p>", ""))
    assert verdict(sources) == OK
    assert "1 with no description" in sources[0].detail


def test_blank_canvas_is_expected_when_a_course_site_holds_the_work(tmp_path):
    assert verdict(run(tmp_path, course("", ""), {"external_site": {"base_url": "x"}})) == OK
