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
import sys
import pathlib
import unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _schema import NormTitle   # noqa: E402  (path set above)

_STRIP = re.compile(r"[^a-z0-9]")


def norm_title(t: object) -> NormTitle:
    """Comparable form of a title. Not reversible; for joining only.

    Returns `NormTitle`, not `str`, so the join key cannot be mistaken for a
    displayable title. No dispatch owned this file, so §4's adoption of the
    name stopped one function short of its producer -- which is the only place
    a `NewType` can be introduced without a wrapper at every call site.
    """
    flat = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode()
    return NormTitle(_STRIP.sub("", flat.lower()))
