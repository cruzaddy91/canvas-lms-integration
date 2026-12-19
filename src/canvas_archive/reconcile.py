"""Decide whether a run really succeeded, by comparing promised with delivered.

A count of files written cannot answer that question. A course can produce a file
for every assignment while the site that holds the real content returned nothing.
So each source reports which items it was expected to supply and which it did, and
the verdict comes from the difference.

    per source   delivered nothing            -> EMPTY
                 delivered some, not all      -> PARTIAL
                 delivered everything         -> OK

    whole run    any required source EMPTY    -> FAILED    (nothing is committed)
                 any other shortfall          -> DEGRADED  (committed, named out loud)
                 otherwise                    -> OK

A source that promised nothing counts as EMPTY: if a profile names a site but no
assignment matches its patterns, the configuration is wrong and should say so.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

OK, PARTIAL, EMPTY = "OK", "PARTIAL", "EMPTY"
DEGRADED, FAILED = "DEGRADED", "FAILED"


@dataclass
class SourceReport:
    name: str
    expected: list[str] = field(default_factory=list)
    delivered: list[str] = field(default_factory=list)
    required: bool = True
    detail: str = ""

    @property
    def missing(self) -> list[str]:
        """Multiset difference, so two assignments sharing a name are both tracked."""
        return sorted((Counter(self.expected) - Counter(self.delivered)).elements())

    @property
    def status(self) -> str:
        if not self.delivered:
            return EMPTY
        return PARTIAL if self.missing else OK


def verdict(sources: list[SourceReport]) -> str:
    if not sources or any(s.required and s.status == EMPTY for s in sources):
        return FAILED
    return DEGRADED if any(s.status != OK for s in sources) else OK


def reconcile(sources: list[SourceReport]) -> list[str]:
    """One readable line per source, naming what is missing."""
    lines = []
    for s in sources:
        line = f"{s.name}: {s.status}, {len(s.delivered)} of {len(s.expected)} delivered"
        if s.detail:
            line += f" ({s.detail})"
        if s.missing:
            shown = ", ".join(s.missing[:5])
            more = len(s.missing) - 5
            line += f"; missing {shown}" + (f" and {more} more" if more > 0 else "")
        lines.append(line)
    return lines
