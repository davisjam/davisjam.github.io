"""Which of the CV's three grant sections a grant record belongs to.

The CV splits funding three ways and numbers each list separately --
`[G-N]` external, `[IG-N]` Purdue-internal, `[GK-N]` gifts in kind -- and the
website's funding rail mints the same prefixes when it has to number a grant
the reference file never saw. Two consumers, one rule, so it has one home
(the same argument `_titles.py` makes for the title join key).

`export/site_funding.py` held the only copy. It is a `sponsor` test rather
than a record field because nothing in a `Grant` says "internal": the three
Purdue-internal awards are exactly the three records with no `_site_id`, and
keying off the ABSENCE of a provenance field would make the classification
depend on whether the website happened to list the grant.

A gift in kind is the easy case -- `gift_kind` is only ever set on one, by
`migrate/grants.py`, which promotes it out of the sponsor slot.
"""

from __future__ import annotations

import re
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _schema import Grant   # noqa: E402  (path set above)

# Purdue-internal funders. Carried verbatim from `export/site_funding.py`,
# where giving a Purdue-internal award an external `G-` id inflated the
# external count and tripped the CV-parity check.
INTERNAL_SPONSOR = re.compile(r"(?i)purdue|provost|\bECE\b|VEIL|college of")


def is_internal_sponsor(sponsor: object) -> bool:
    """True for a Purdue-internal funder -- the Provost, ECE, VEIL."""
    return bool(INTERNAL_SPONSOR.search(str(sponsor or "")))


def grant_section(rec: Grant) -> str:
    """`G` / `IG` / `GK` -- the CV label prefix this record is listed under."""
    if "gift_kind" in rec:
        return "GK"
    return "IG" if is_internal_sponsor(rec.get("sponsor")) else "G"
