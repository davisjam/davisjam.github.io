"""The CV exporter's year slot and venue wording.

Two fields in this area have each caused a wrong CV to reach Overleaf, so both
are pinned here rather than trusted to review.
"""

from __future__ import annotations

import pytest

from _schema import Year
from conftest import PROJECT
from cv_tex import year_slot


# --------------------------------------------------------------------------
# the year slot
# --------------------------------------------------------------------------

def test_venue_tag_derives_its_year_suffix() -> None:
    r"""`\VenueTag{2026}{CCS}` renders CCS'26 -- the year stated ONCE, in the
    argument, with LaTeX deriving the suffix. The literal `{2026}{CCS'26}` form
    stated it twice and the two drifted: one entry carried EMSE'26 beside a
    year argument of 2027."""
    assert year_slot({"year": Year(2026), "venue_short": "CCS"}) == r"\VenueTag{2026}{CCS}"


def test_venue_tag_carries_a_track_as_an_optional_argument() -> None:
    """The track follows the YEAR -- "VLDB'20--Industry track" -- so it cannot
    be glued onto the acronym."""
    got = year_slot({"year": Year(2020), "venue_short": "VLDB",
                     "venue_track": "--Industry track"})
    assert got == r"\VenueTag[--Industry track]{2020}{VLDB}"


def test_a_tag_that_disputes_the_year_is_left_literal() -> None:
    """REGRESSION guard. Where the acronym still carries a year, the migration
    could not reconcile it with the record's -- which of the two is right is a
    question about the publication. Rewriting it would pick an answer."""
    got = year_slot({"year": Year(2027), "venue_short": "EMSE'26"})
    assert got == r"\AnnualReviewHighlight{2027}{EMSE'26}"
    assert "VenueTag" not in got


def test_no_acronym_renders_the_year_and_invents_nothing() -> None:
    """REGRESSION. Absence of an acronym is AUTHORED INTENT. Deriving one from
    the venue registry put tags on 35 entries where the author had written a
    plain year, and `\\AnnualReviewHighlight` always typesets its second
    argument -- so the derived tags changed the rendered CV."""
    assert year_slot({"year": Year(2026)}) == r"\AnnualReviewHighlight{2026}{2026}"


def test_no_year_renders_nothing() -> None:
    assert year_slot({"venue_short": "CCS"}) == ""


@pytest.mark.parametrize("short", ["CCS", "ESEC/FSE", "USENIX Security", "AAAI"])
def test_acronyms_survive_tex_escaping_unchanged(short: str) -> None:
    """None of the real acronyms contain a TeX special, so escaping must be a
    no-op on them. A `/` escaped into `\\/` would silently corrupt ESEC/FSE."""
    assert year_slot({"year": Year(2026), "venue_short": short}) == \
        r"\VenueTag{2026}{" + short + "}"


# --------------------------------------------------------------------------
# ordering must be a function of the data, not of the previous run
# --------------------------------------------------------------------------

def test_entries_sort_on_a_stable_key_not_the_positional_id() -> None:
    """REGRESSION. Entries sorted by `(-year, str(_cv_id))`, and `_cv_id` is
    the positional number this exporter REASSIGNS on the next line. Two faults
    in one key: the string compare put "C-10" before "C-2", and each
    regeneration renumbered the entries so the next one sorted by the new
    numbers. The CV reshuffled every cycle without converging -- a 263-line
    diff in which everything from C-4 down had moved.

    Pinned by reading the source, because the behaviour only shows up across
    two runs and a test that regenerates twice is slow and needs the real CV.
    `test_architecture_lint.py` covers the structural half; this covers intent.
    """
    src = (PROJECT / "generator/export/cv_tex.py").read_text()
    sort_lines = [ln for ln in src.splitlines()
                  if ".sort(" in ln and "by_section" in ln]
    assert len(sort_lines) == 1, f"expected one sort, found {sort_lines}"
    line = sort_lines[0]
    assert '"key"' in line or "'key'" in line, \
        f"ordering must break ties on the stable record key: {line.strip()}"
    assert "_cv_id" not in line, \
        f"ordering must not depend on the positional id it reassigns: {line.strip()}"


def test_the_page_count_guard_is_idempotent() -> None:
    r"""REGRESSION. The guard rewrites "#7~pages." into
    "\ifx\relax#7\relax\else #7~pages.\fi" -- whose output still CONTAINS
    "#7~pages.", so a second run wrapped it again and nested one \ifx deeper
    every time.

    It renders identically at every nesting depth, so only a round-trip caught
    it: the exporter was quietly rewriting the AUTHORED macro definitions it
    promises never to touch. The lookbehind is what makes it a no-op the
    second time.
    """
    import re as _re
    src = (PROJECT / "generator/export/cv_tex.py").read_text()
    sub = [ln for ln in src.splitlines() if "re.subn(" in ln and "pages" in ln]
    assert len(sub) == 1, f"expected one guard substitution, found {sub}"
    assert "(?<!" in sub[0], \
        f"guard must not match its own output: {sub[0].strip()}"

    # And the property itself, on the pattern in isolation.
    pat = r"(?<!\\else )(#\d)~pages\."
    body = r"\noindent #2. #3 (#4). #7~pages."
    once = _re.sub(pat, lambda m: r"\ifx\relax" + m.group(1)
                   + r"\relax\else " + m.group(1) + r"~pages.\fi", body)
    twice = _re.sub(pat, lambda m: r"\ifx\relax" + m.group(1)
                    + r"\relax\else " + m.group(1) + r"~pages.\fi", once)
    assert once == twice, f"guard is not idempotent:\n  {once}\n  {twice}"
