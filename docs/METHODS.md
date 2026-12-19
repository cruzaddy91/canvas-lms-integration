# Methods

How the tool decides what to fetch, where it belongs, and whether the run can be trusted.

## 1. Reconcile promised against delivered

Source: [`reconcile.py`](../src/canvas_archive/reconcile.py)

Each source reports two lists, the items it was expected to supply and the items it did supply. The expected list for an outside site comes from the profile. Every assignment whose name matches one of the profile's patterns is a promise.

For Canvas itself, every listed assignment is a promise. An assignment whose attachment failed to download counts as missing, even though its file was written. A course where every description is blank delivers nothing, unless its profile names a course site.

```text
missing  = multiset(expected) - multiset(delivered)

source   = EMPTY    if nothing was delivered
           PARTIAL  if something is missing
           OK       otherwise

run      = FAILED   if any required source is EMPTY
           DEGRADED if any source is not OK
           OK       otherwise
```

Two choices matter here.

- **Multiset, not set.** Canvas allows two assignments with the same name. A set would collapse them and hide a missing one.
- **No promise is a failure.** If a profile names a site and no assignment matches its patterns, the source is EMPTY. That is a configuration error, and reporting OK would hide it.

The cost is linear in the number of assignments, plus a sort of the missing names.

## 2. Check the response before trusting the page

Source: `_render_via_chrome` in [`external_site.py`](../src/canvas_archive/extractors/external_site.py)

Headless Chrome renders a server's 403 page as valid, non-empty HTML. The tool requests the address first and launches Chrome only on HTTP 200.

Known limit. A site that answers 200 with a sign-in page would still pass this check.

## 3. Fall back in order of cost

1. Mirror the course site once with `wget`.
2. Match each assignment to a page in the mirror.
3. If the mirror holds none of the expected pages and the profile allows it, render each candidate page in headless Chrome, which runs the page's JavaScript.

## 4. Match assignments to pages by pattern

A profile maps assignment names to addresses, so a new course needs a small YAML file and no code.

```yaml
assignment_patterns:
  - regex: "^lab(\\d+)$"
    candidates: ["labs/lab{n}/index.html", "labs/lab{n}/lab{n}.pdf"]
```

Patterns are tried in order, then candidates in order, and the first page that exists wins.

## 5. Read schedule tables

Source: [`course_home_table.py`](../src/canvas_archive/core/course_home_table.py)

Some instructors post work in a schedule table on the course home page. The parser finds the assignments column by header text, or by which column holds the most links. It then walks the cells in document order and attaches each file to the most recent assignment link.

## 6. Safe to run again

- Output is rebuilt each run, and a commit happens only when the content changed.
- Nothing is pushed unless asked. After a push, the local and remote commit hashes are compared.
- A FAILED verdict stops the run before the commit step.
