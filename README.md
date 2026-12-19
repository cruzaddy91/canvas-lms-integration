# Canvas LMS integration

<p align="center">
  <a href="https://github.com/cruzaddy91/canvas-lms-integration/actions/workflows/ci.yml"><img src="https://github.com/cruzaddy91/canvas-lms-integration/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
</p>

A Python tool that pulls course material from the Canvas Learning Management System (LMS) and from instructors' own course sites, then proves the result is complete before saving it.

I wrote it to keep a private archive of my own coursework, using my own student access. It has archived 21 courses.

## Contents

| Section | Purpose |
| :-- | :-- |
| [The problem](#the-problem) | The failure that shaped the design |
| [Try it](#try-it) | Run it in a minute, no Canvas account needed |
| [How it works](#how-it-works) | The process, end to end |
| [Use it on real courses](#use-it-on-real-courses) | Setup and commands |
| [Code map](#code-map) | Where to look |

## The problem

On one course, the instructor's site returned nothing. The run still wrote 33 assignment files, one per assignment in Canvas, and reported success. The check counted files. It never asked whether the site had delivered anything.

On another course, the site refused access, and the refusal page was saved as if it were the homework.

Neither run raised an error. My first fix only caught runs that wrote zero files, so the first failure would still have passed. The tool now compares what each source promised with what it delivered, and a required source that delivers nothing stops the run.

## Try it

You need Python 3.12, [uv](https://github.com/astral-sh/uv) and `wget`. Chrome is optional.

```bash
git clone https://github.com/cruzaddy91/canvas-lms-integration.git
cd canvas-lms-integration
uv sync --extra dev
uv run canvas-archive demo
```

The demo starts a small local server that imitates the Canvas REST API and a course site. The real client library and the real extractor run against it.

```text
SCENARIO     WHAT HAPPENS                       FILE COUNT  VERDICT
healthy      site serves every page             pass        OK
partial      site is missing one page           pass        DEGRADED
               canvas_api: OK, 5 of 5 delivered
               external_site: PARTIAL, 4 of 5 delivered; missing Homework 4
gone         site returns 404 for everything    pass        FAILED
               canvas_api: OK, 5 of 5 delivered
               external_site: EMPTY, 0 of 5 delivered (HTTP 404); missing Homework 1, Homework 2, Homework 3, Homework 4, Homework 5
blocked      site answers with a 403 page       pass        FAILED
               canvas_api: OK, 5 of 5 delivered
               external_site: EMPTY, 0 of 5 delivered (HTTP 403); missing Homework 1, Homework 2, Homework 3, Homework 4, Homework 5
javascript   pages are built in the browser     pass        OK
```

The **file count** column is the old check. It passes the two runs that failed.

## How it works

```mermaid
flowchart TD
  A[Canvas REST API] -->|assignments, groups, files| C[Extract]
  B[Course site] -->|pages matched by profile patterns| C
  C --> D[Convert HTML to Markdown]
  D --> E{Reconcile<br/>promised vs delivered}
  E -->|required source empty| F[FAILED<br/>stop, nothing committed]
  E -->|something missing| G[DEGRADED<br/>commit, name what is missing]
  E -->|all delivered| H[OK<br/>commit]
  G --> I[Private GitHub repository]
  H --> I
```

[docs/METHODS.md](docs/METHODS.md) explains the algorithms and their limits.

## Use it on real courses

Create a `.env` file in the project folder.

| Variable | Meaning |
| :-- | :-- |
| `CANVAS_URL` | Your school's Canvas address |
| `CANVAS_TOKEN` | Access token from Canvas, under Account, Settings |
| `CANVAS_ARCHIVE_GITHUB_OWNER` | GitHub account that will hold the private archives |
| `CANVAS_ARCHIVE_ROOT` | Local folder for archives, default `~/canvas-archives` |

```bash
uv run canvas-archive list              # courses you can see
uv run canvas-archive run <canvas_id>   # extract, reconcile, commit locally
uv run canvas-archive push <canvas_id>  # push after you have looked at it
```

Terraform creates one private repository per course. Most courses need no configuration. For a course with its own website, copy [`profiles/_example.yaml`](profiles/_example.yaml).

## Code map

| Path | What it does |
| :-- | :-- |
| [`src/canvas_archive/reconcile.py`](src/canvas_archive/reconcile.py) | Decides OK, DEGRADED or FAILED |
| [`src/canvas_archive/extractors/`](src/canvas_archive/extractors) | One strategy for Canvas alone, one for Canvas plus a course site |
| [`src/canvas_archive/core/`](src/canvas_archive/core) | Canvas access, HTML conversion, schedule tables, git |
| [`src/canvas_archive/pipeline.py`](src/canvas_archive/pipeline.py) | Runs the steps in order |
| [`src/canvas_archive/demo.py`](src/canvas_archive/demo.py) | The local stand-in and its scenarios |
| [`infra/`](infra) | Terraform for the private repositories |
| [`tests/`](tests) | Unit tests, plus end-to-end runs against the stand-in |

Course material is never stored here. See [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
