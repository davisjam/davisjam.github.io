"""How a record key is built, in one place.

Three migrations -- publications, grants, activities -- each grew their own
`make_key` with their own copy of the stopword set, and the copies had
already DRIFTED: grants omitted "at", publications carried nine words the
others did not. That matters more than it looks. The key is what the tenure
packet joins its page cache and corresponding-author map on, so a key that
shifts because one copy of a word list moved is a silent join failure, not a
cosmetic change.

The LEAD token still differs by record type and should -- a publication is
keyed by its first author's surname, a grant by its sponsor, an activity by
its subject. Only the shared parts live here: the stopword set and the
content-word pick.
"""

from __future__ import annotations

import re
import unicodedata

# The union of what the three copies held. Deliberately a single set: a word
# that is noise in a title is noise in every title.
STOPWORDS = frozenset({
    "a", "an", "the", "on", "of", "in", "for", "and", "is", "are",
    "to", "with", "at", "how", "what", "why", "do", "does", "not",
})


def slug(s: object, limit: int = 24) -> str:
    """Lowercase ASCII letters and digits only -- safe as a filename."""
    flat = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", flat.lower())[:limit]


def content_word(text: object, default: str = "untitled") -> str:
    """The first word of three-plus letters that is not a stopword."""
    for w in re.findall(r"[A-Za-z]{3,}", str(text or "")):
        if w.lower() not in STOPWORDS:
            return w.lower()
    return default


def compose(lead: object, year: object, text: object,
            default: str = "untitled") -> str:
    """`davis2027cheap` -- lead token, year, first content word."""
    return f"{slug(lead) or 'anon'}{year or 'nd'}{content_word(text, default)}"
