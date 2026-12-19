"""Real client library, real extractor, real HTTP, against the local stand-in."""

import shutil

import pytest

from canvas_archive.demo import SCENARIOS, chrome_available, run_scenario, stand_in

pytestmark = pytest.mark.skipif(shutil.which("wget") is None, reason="wget not installed")
BY_KEY = {s.key: s for s in SCENARIOS}


@pytest.fixture(scope="module")
def base():
    with stand_in() as url:
        yield url


@pytest.mark.parametrize("key", ["healthy", "partial", "gone", "blocked"])
def test_verdict_matches_what_happened(base, key, tmp_path):
    _, got, lines, log = run_scenario(base, BY_KEY[key], tmp_path)
    assert got == BY_KEY[key].expected, "\n".join([*lines, log])


@pytest.mark.parametrize("key", ["gone", "blocked"])
def test_file_count_alone_passes_the_runs_that_failed(base, key, tmp_path):
    count_check, got, _, _ = run_scenario(base, BY_KEY[key], tmp_path)
    assert (count_check, got) == ("pass", "FAILED")


def test_pagination_collects_every_assignment(base, tmp_path):
    run_scenario(base, BY_KEY["healthy"], tmp_path)
    files = sorted(p.stem for p in (tmp_path / "assignments").rglob("*.md"))
    assert files == [f"Homework {n}" for n in range(1, 6)]


def test_content_comes_from_the_matching_page(base, tmp_path):
    run_scenario(base, BY_KEY["healthy"], tmp_path)
    text = next((tmp_path / "assignments").rglob("Homework 3.md")).read_text()
    assert "Build widget number 3." in text


def test_error_page_is_never_saved_as_content(base, tmp_path):
    run_scenario(base, BY_KEY["blocked"], tmp_path)
    saved = "".join(p.read_text() for p in tmp_path.rglob("*.md"))
    assert "permission" not in saved


@pytest.mark.skipif(not chrome_available(), reason="Chrome not installed")
def test_javascript_pages_are_recovered(base, tmp_path):
    _, got, lines, log = run_scenario(base, BY_KEY["javascript"], tmp_path)
    assert got == "OK", "\n".join([*lines, log])
