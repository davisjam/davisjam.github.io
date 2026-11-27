"""Where a grant's public record lives.

An NSF award URL is the award number in a template -- all nine NSF grants
carrying a `url` store exactly
https://www.nsf.gov/awardsearch/show-award/?AWD_ID=<number>. Storing both is
two representations of one fact, and it showed: G-12 has a number and no url,
so it rendered unlinked everywhere while its nine siblings linked.

Deriving closes that without touching the records. The stored url still wins
when present, because a non-NSF sponsor's page follows no pattern and must be
written down.
"""

from __future__ import annotations

NSF_AWARD = "https://www.nsf.gov/awardsearch/show-award/?AWD_ID={}"


def award_url(g: dict) -> str | None:
    """The public page for a grant, or None when there is nothing to link."""
    if g.get("url"):
        return g["url"]
    number = g.get("number")
    if number and "National Science" in (g.get("sponsor") or ""):
        return NSF_AWARD.format(number)
    return None
