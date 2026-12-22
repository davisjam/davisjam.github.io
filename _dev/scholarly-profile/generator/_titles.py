"""How two spellings of a title are compared, in one place.

The reconciliation report and the migration both JOIN records on title, and
they had identical copies of this function. Identical today is the problem:
if one drifts, the report says two works are the same while the migration
treats them as different, or the reverse -- and neither errors. Every defect
in this pipeline so far has been of that shape, so the join key gets one
home, the same way `venue_match` owns venue-name comparison.

Deliberately aggressive: case, punctuation, whitespace and accents all go,
because title spellings differ in exactly those ways across the CV, the
website and the bib. What it does NOT do is drop subtitles -- two papers can
share a lead phrase, and collapsing them would merge distinct works.
"""

from __future__ import annotations

import re
import unicodedata

_STRIP = re.compile(r"[^a-z0-9]")


def norm_title(t: object) -> str:
    """Comparable form of a title. Not reversible; for joining only."""
    flat = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode()
    return _STRIP.sub("", flat.lower())
