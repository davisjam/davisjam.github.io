"""The CV exporter's year slot, venue wording and grant blocks.

Two fields in this area have each caused a wrong CV to reach Overleaf, so both
are pinned here rather than trusted to review.
"""

from __future__ import annotations

import pytest

from _grants import grant_section
from _schema import Grant, Year, load_grants
from conftest import PROJECT
from cv_tex import (CV_CONSTANTS, GRANT_SIGNATURE, delete_sloan_mode,
                    grant_item, grant_text, grant_title, grant_years,
                    grant_role_is_narrowed, harvest_authored_grants,
                    visible_year_text, year_slot)

GRANT_RECORDS = PROJECT / "profiles/davisjam/grants/public"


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


# --------------------------------------------------------------------------
# Sloan mode, deleted
# --------------------------------------------------------------------------

_DEAD = "\n".join([
    r"\iffalse",
    r"\item \SingleInstitutionGrant{T}{PI}{S}{2020}{1}{1}{Sole PI}",
    r"\fi",
    "",
])
_LIVE = "\n".join([
    r"\iffalse",
    r"\item \PeerReviewedConferenceEntry{T}{A}{V}{2020}{}{}{}",
    r"\fi",
    "",
])


def test_a_dead_iffalse_grant_list_is_removed() -> None:
    r"""The three `\iffalse` copies of the grant list are what made the CV's
    role convention drift: one of them still used `\GrantEntry`, whose role
    argument carried "(Co-PI: Aravind Machiry)" where the live list had moved
    that to a separate personnel argument years earlier."""
    out, done = delete_sloan_mode(_DEAD)
    assert out == ""
    assert len(done) == 1


def test_an_iffalse_block_without_grants_is_left_alone() -> None:
    r"""Removal is by CONTENT. The CV has nine `\iffalse` blocks and only three
    held a grant list; a position-based rule would have taken the other six,
    and one of those contains a nested `\ifAnnualReview` whose `\fi` would have
    been orphaned."""
    out, done = delete_sloan_mode(_LIVE)
    assert out == _LIVE
    assert done == []


def test_deleting_sloan_mode_is_idempotent() -> None:
    """REGRESSION guard of the same shape as the page-count one below: the
    exporter runs against a `.tex` it may itself have written, and a transform
    that is not a no-op the second time rewrites authored source every run."""
    once, first = delete_sloan_mode(_DEAD + _LIVE)
    twice, second = delete_sloan_mode(once)
    assert once == twice
    assert first and not second


def test_a_duplicated_anchor_is_refused_rather_than_guessed() -> None:
    """Each excision is anchored on a string that occurs once. Two matches mean
    the CV grew a second copy of the branch, and picking one would delete the
    wrong grants silently."""
    branch = "\n".join([
        r"\ifSloanTrim",
        r"\NewSubPart{Other external research support}",
        r"\else",
        r"KEEP",
        r"\fi",
        "",
    ])
    out, _ = delete_sloan_mode(branch)
    assert out == "KEEP\n"
    with pytest.raises(SystemExit):
        delete_sloan_mode(branch + branch)


# --------------------------------------------------------------------------
# the grant blocks
# --------------------------------------------------------------------------

def _records() -> list[Grant]:
    return load_grants(GRANT_RECORDS)


def test_the_macro_is_chosen_by_the_institution_share_field() -> None:
    """The discriminator, checked against the records rather than asserted: a
    record with `institution_share_usd` becomes `\\MultiInstitutionGrant` and
    takes an 8th argument for it.

    Looked up, not hardcoded -- the counts are a fact about the record tree and
    a test that restates them goes stale silently when a grant is added.
    """
    recs = _records()
    multi = [r for r in recs if "institution_share_usd" in r]
    assert multi, "no multi-institution grant in the records"
    for r in recs:
        item = grant_item(r, None, {})
        want = "MultiInstitutionGrant" if r in multi else "SingleInstitutionGrant"
        assert item.startswith("\\item \\" + want + "{"), r.get("key")
        assert item.count("}{") + 1 >= len(GRANT_SIGNATURE[want])


def test_the_sponsor_prefix_and_award_number_go_back_onto_the_title() -> None:
    r"""`ingest/grants.py` splits "NSF \#2541917: CAREER: ..." into three
    fields; this is the half of the round trip that proves the split was
    lossless. A gift is the special case: `migrate/grants.py` promotes its
    funder out of the title, and it has to be put back."""
    assert grant_title({"sponsor_short": "NSF", "number": "2541917",
                        "title": "CAREER: PTM-SEER"}) == r"NSF \#2541917: CAREER: PTM-SEER"
    assert grant_title({"sponsor_short": "Rolls Royce",
                        "title": "Dynamic Analysis"}) == "Rolls Royce: Dynamic Analysis"
    assert grant_title({"title": "Qualcomm Innovation Fellowship"}) == \
        "Qualcomm Innovation Fellowship"
    assert grant_title({"sponsor": "Intel", "gift_kind": "Gift in Kind (Equipment)",
                        "title": "Gift of Laptops"}) == "Intel: Gift of Laptops"


def test_unicode_punctuation_goes_back_to_tex() -> None:
    """REGRESSION. `clean()` folds TeX punctuation into Unicode on the way in --
    `---` to an em dash, ``` ``x'' ``` to curly quotes. Emitting the Unicode
    back would leave the CV's sponsor as "OpenAI — Cybersecurity", which is a
    different character set in the PDF and a different line break."""
    assert grant_text("OpenAI — Cybersecurity") == "OpenAI --- Cybersecurity"
    assert grant_text("the “AI grants” program") == "the ``AI grants'' program"
    assert grant_text("Electrical & Computer") == r"Electrical \& Computer"
    assert grant_text("NSF #2107020") == r"NSF \#2107020"


def test_the_year_argument_is_wrapped_for_the_annual_review() -> None:
    r"""`\AnnualReviewHighlight` typesets its SECOND argument either way and
    highlights only when the first matches `\AnnualReviewYear`, so wrapping
    every entry changes the source and not the page -- and makes the highlight
    follow the record's year instead of a hand edit."""
    assert grant_years({"start_year": Year(2026), "end_year": Year(2031)}) == \
        r"\AnnualReviewHighlight{2026}{2026--2031}"
    assert grant_years({"start_year": Year(2022)}) == r"\AnnualReviewHighlight{2022}{2022}"
    assert grant_years({}) == ""


def test_the_visible_year_text_is_the_second_argument() -> None:
    r"""What decides whether an authored year argument is carried. The CV is
    inconsistent in a way that SHOWS: `{2024}{2024--2026}` wraps the range and
    `{2024}{2024}-2025` leaves the tail outside, which renders an ASCII hyphen
    where its neighbours render an en dash."""
    assert visible_year_text(r"\AnnualReviewHighlight{2024}{2024--2026}") == "2024--2026"
    assert visible_year_text(r"\AnnualReviewHighlight{2024}{2024}-2025") == "2024-2025"
    assert visible_year_text("2021--2022") == "2021--2022"


def test_an_authored_role_is_carried_only_when_it_names_the_record_role() -> None:
    """REGRESSION guard on a promotion. The records hold "PI" / "Co-PI" and the
    CV writes "Co-PI (Purdue University is lead)"; a containment test without
    the boundary would let a record that says "PI" adopt an authored "Co-PI"
    and print a co-investigator as the lead."""
    assert grant_role_is_narrowed("PI", "Purdue PI (Columbia University is lead)")
    assert grant_role_is_narrowed("Co-PI", "Co-PI (Purdue University is lead)")
    assert not grant_role_is_narrowed("PI", "Co-PI")
    assert not grant_role_is_narrowed("PI", "PI")


def test_every_record_is_sent_to_the_section_the_cv_lists_it_under() -> None:
    """The three-way split, checked against the authored CV rather than
    asserted. `grant_section` reads the SPONSOR because no field says
    "internal": the three Purdue-internal awards are exactly the three records
    with no `_site_id`, and keying off a missing provenance field would make
    the classification depend on the website."""
    authored = harvest_authored_grants((PROJECT / "build/cv-regenerated.tex").read_text())
    assert authored.entries == len(_records())
    for rec in _records():
        hit = authored.lookup(rec)
        assert hit is not None, f"{rec.get('key')} has no authored counterpart"
        assert hit.section == grant_section(rec), rec.get("key")


def test_the_two_reconciling_totals_are_pinned_to_the_records() -> None:
    """The internal and gift headings are the two money figures that DO
    reconcile, so they are the two that can be pinned. They are computed from
    the records and compared to the CV's own literal -- if a record's amount is
    edited without the heading, this is what says so.

    The three external figures are deliberately absent: they do not reconcile,
    and a test that encoded the gap would pin the discrepancy in place.
    """
    recs = _records()
    for section, name in (("IG", "Internal Grants heading"),
                          ("GK", "Gifts in Kind heading")):
        got = sum(r.get("total_usd", 0) for r in recs if grant_section(r) == section)
        assert got == CV_CONSTANTS[name], f"[{section}-N] totals {got}"
