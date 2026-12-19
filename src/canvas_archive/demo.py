"""Run the real extractor against a local stand-in for Canvas and a course site.

No account, token or network access is needed. The stand-in speaks enough of the
Canvas REST API (including Link-header pagination) for the real client library to
work against it, and serves one course site per failure mode. All course content
here is invented.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import tempfile
import threading
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from canvasapi import Canvas

from .assignment_md_verify import verify_assignment_markdown, verify_not_empty
from .extractors import get_strategy
from .extractors.external_site import _DEFAULT_CHROME
from .reconcile import DEGRADED, FAILED, OK, reconcile, verdict

PAGE_SIZE = 2
COURSE = {"id": 1, "name": "Intro to Widgets 26SP", "course_code": "CS-100-01"}
GROUPS = [{"id": 10, "name": "Homework"}]
ASSIGNMENTS = [
    {
        "id": 100 + n,
        "name": f"Homework {n}",
        "assignment_group_id": 10,
        "description": "<p>Complete the assignment on the course site.</p>",
    }
    for n in range(1, 6)
]
HOMEWORK = "<html><body><main><h1>Homework {n}</h1><p>Build widget number {n}.</p></main></body></html>"
JS_HOMEWORK = (
    "<html><body><main id='m'></main><script>"
    "document.getElementById('m').innerHTML='<h1>Homework {n}</h1><p>Build widget number {n}.</p>'"
    "</script></body></html>"
)


@dataclass(frozen=True)
class Scenario:
    key: str
    story: str
    expected: str
    js_fallback: bool = False


SCENARIOS = (
    Scenario("healthy", "site serves every page", OK),
    Scenario("partial", "site is missing one page", DEGRADED),
    Scenario("gone", "site returns 404 for everything", FAILED),
    Scenario("blocked", "site answers with a 403 page", FAILED, js_fallback=True),
    Scenario("javascript", "pages are built in the browser", OK, js_fallback=True),
)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        pass

    def _send(self, code: int, body: str, ctype: str, headers: dict[str, str] | None = None) -> None:
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if url.path.startswith("/api/v1/"):
            self._api(url.path, int(parse_qs(url.query).get("page", ["1"])[0]))
        elif m := re.fullmatch(r"/site/(\w+)/(.*)", url.path):
            self._site(m.group(1), m.group(2))
        else:
            self._send(404, "not found", "text/plain")

    def _api(self, path: str, page: int) -> None:
        if path == "/api/v1/courses/1":
            self._send(200, json.dumps(COURSE), "application/json")
            return
        rows = {
            "/api/v1/courses/1/assignment_groups": GROUPS,
            "/api/v1/courses/1/assignments": ASSIGNMENTS,
        }.get(path)
        if rows is None:
            self._send(404, "{}", "application/json")
            return
        start = (page - 1) * PAGE_SIZE
        headers = {}
        if start + PAGE_SIZE < len(rows):
            base = f"http://{self.headers['Host']}{path}"
            headers["Link"] = f'<{base}?page={page + 1}>; rel="next"'
        self._send(200, json.dumps(rows[start : start + PAGE_SIZE]), "application/json", headers)

    def _site(self, key: str, rest: str) -> None:
        if key == "blocked":
            page = "<html><body><h1>Forbidden</h1><p>You don't have permission.</p></body></html>"
            self._send(403, page, "text/html")
            return
        m = re.fullmatch(r"hw(\d)\.html", rest)
        if key == "gone" or (key == "partial" and m and m.group(1) == "4"):
            self._send(404, "<html><body>Not Found</body></html>", "text/html")
        elif m:
            template = JS_HOMEWORK if key == "javascript" else HOMEWORK
            self._send(200, template.replace("{n}", m.group(1)), "text/html")
        elif rest in ("", "index.html"):
            links = "".join(f'<a href="hw{n}.html">Homework {n}</a>' for n in range(1, 6))
            if key == "javascript":
                links = "<script>/* links are added in the browser */</script>"
            self._send(200, f"<html><body>{links}</body></html>", "text/html")
        else:
            self._send(404, "not found", "text/plain")


@contextlib.contextmanager
def stand_in() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def chrome_available() -> bool:
    return Path(os.environ.get("CHROME") or _DEFAULT_CHROME).exists()


def run_scenario(base: str, scenario: Scenario, out_dir: Path) -> tuple[str, str, list[str], str]:
    """Return (file-count check, verdict, report lines, extractor log)."""
    profile = {
        "strategy": "external_site",
        "external_site": {
            "base_url": f"{base}/site/{scenario.key}/",
            "mirror_wait_seconds": 0,
            "mirror_quiet": True,
            "js_render_fallback": scenario.js_fallback,
            "assignment_patterns": [{"regex": r"^homework (\d+)$", "candidates": ["hw{n}.html"]}],
        },
    }
    log = io.StringIO()
    with warnings.catch_warnings(), contextlib.redirect_stdout(log):
        warnings.simplefilter("ignore")  # the client warns that the stand-in is not HTTPS
        course = Canvas(base, "demo-token").get_course(1)
        result = get_strategy("external_site").extract(course, profile, out_dir)
    issues = verify_assignment_markdown(out_dir) + verify_not_empty(result.assignments_written)
    return (
        "FAIL" if issues else "pass",
        verdict(result.sources),
        reconcile(result.sources),
        log.getvalue(),
    )


def run_demo(out: Path | None = None, verbose: bool = False) -> int:
    """Print what each failure mode looks like. Returns 0 when every verdict is as expected."""
    root = out or Path(tempfile.mkdtemp(prefix="canvas-demo-"))
    wrong = 0
    print(f"{'SCENARIO':<12} {'WHAT HAPPENS':<34} {'FILE COUNT':<11} VERDICT")
    with stand_in() as base:
        for s in SCENARIOS:
            if s.key == "javascript" and not chrome_available():
                print(f"{s.key:<12} {s.story:<34} {'':<11} skipped, set CHROME to run it")
                continue
            count_check, got, lines, log = run_scenario(base, s, root / s.key)
            flag = "" if got == s.expected else f"  (expected {s.expected})"
            wrong += got != s.expected
            print(f"{s.key:<12} {s.story:<34} {count_check:<11} {got}{flag}")
            for line in lines if got != OK or verbose else []:
                print(f"{'':<12}   {line}")
            if verbose:
                print(log)
    print(f"\nOutput: {root}")
    return 1 if wrong else 0
