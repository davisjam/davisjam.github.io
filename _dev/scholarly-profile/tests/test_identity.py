"""The identity model: how a title is compared and how a record key is built.

Pinned first, before anything else in this project gets a test, because every
other stage joins through these four functions. `compose` builds the key the
tenure packet uses to join its page cache and its corresponding-author map, so
a key that shifts for a reason nobody intended is a silent join failure -- the
record is simply absent from the output and the run reports success.

Three of these tests exist because of a specific defect, not because of a
coverage target. Those are named for the defect and say what it was.
"""

from __future__ import annotations

import unicodedata

import pytest
from hypothesis import given, strategies as st

from _keys import STOPWORDS, compose, content_word, slug
from _titles import norm_title


# --------------------------------------------------------------------------
# norm_title -- the join key for "is this the same work?"
# --------------------------------------------------------------------------

@pytest.mark.parametrize("a, b", [
    ("Cheap Code", "cheap code"),                      # case
    ("Cheap Code", "Cheap  Code"),                     # whitespace
    ("Cheap Code!", "Cheap Code"),                     # punctuation
    ("Cheap-Code", "Cheap Code"),                      # dash
    ("“Cheap Code”", "Cheap Code"),          # curly quotes
    ("Café Code", "Cafe Code"),                   # accent
    ("  Cheap Code  ", "Cheap Code"),                  # surrounding space
])
def test_norm_title_ignores_spelling_differences_across_sources(a: str, b: str) -> None:
    """The CV, the website and the bib differ in exactly these ways."""
    assert norm_title(a) == norm_title(b)


@pytest.mark.parametrize("a, b", [
    ("Cheap Code", "Cheap Code: An Economic Analysis"),
    ("Anti-Phishing Training Does Not Work",
     "Anti-Phishing Training (Still) Does Not Work"),
])
def test_norm_title_keeps_distinct_works_distinct(a: str, b: str) -> None:
    """Subtitles are NOT dropped. Two papers can share a lead phrase, and
    collapsing them would merge distinct works -- the docstring's own claim,
    which nothing checked until now."""
    assert norm_title(a) != norm_title(b)


def test_norm_title_handles_none_and_empty():
    assert norm_title(None) == ""
    assert norm_title("") == ""


@given(st.text())
def test_norm_title_is_idempotent(s: str) -> None:
    """Normalising twice equals normalising once. If this were false, a value
    normalised on the way into a cache and again on the way out would miss."""
    once = norm_title(s)
    assert norm_title(once) == once


@given(st.text())
def test_norm_title_output_is_always_join_safe(s: str) -> None:
    """Output is lowercase alphanumerics only -- the property the join relies
    on, for every input rather than the seven above."""
    assert norm_title(s).isalnum() or norm_title(s) == ""
    assert norm_title(s) == norm_title(s).lower()


# --------------------------------------------------------------------------
# REGRESSION: Unicode normal form
# --------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "Café Code",
    "Košice Workshop",
    "José and Zuñiga",
    "naïve classifier",
])
def test_nfc_and_nfd_spellings_compare_equal(text: str) -> None:
    """REGRESSION. The website's YAML stores DECOMPOSED forms (NFD) and the CV
    extractor emits COMPOSED ones (NFC). The two are canonically equivalent
    Unicode and visually identical, so a join that compares them bytewise drops
    every accented author and title and reports nothing wrong.

    `norm_title` survives this by normalising NFKD then stripping to ASCII;
    the test pins that, because a future "simplify, we only need casefold"
    would pass every other test in this file.
    """
    nfc, nfd = unicodedata.normalize("NFC", text), unicodedata.normalize("NFD", text)
    assert nfc != nfd, "fixture must actually differ, or this proves nothing"
    assert norm_title(nfc) == norm_title(nfd)


@given(st.text())
def test_nfc_nfd_equivalence_holds_for_arbitrary_text(s: str) -> None:
    assert norm_title(unicodedata.normalize("NFC", s)) == \
           norm_title(unicodedata.normalize("NFD", s))


# --------------------------------------------------------------------------
# slug -- must be safe as a filename, because it becomes one
# --------------------------------------------------------------------------

@given(st.text())
def test_slug_is_always_filename_safe(s: str) -> None:
    """Records are written as `<key>.yaml`. A slug containing a path
    separator, a space or a non-ASCII byte is a file written somewhere
    unintended, or a crash mid-migration after some records already landed."""
    out = slug(s)
    assert all(c.islower() or c.isdigit() for c in out), out
    assert "/" not in out and "\\" not in out and " " not in out


@given(st.text(), st.integers(min_value=1, max_value=64))
def test_slug_respects_its_limit(s: str, limit: int) -> None:
    assert len(slug(s, limit=limit)) <= limit


def test_slug_handles_none_and_empty():
    assert slug(None) == ""
    assert slug("") == ""


# --------------------------------------------------------------------------
# content_word -- the trailing token of a key
# --------------------------------------------------------------------------

def test_content_word_skips_stopwords():
    assert content_word("The Age of Delegation") == "age"
    assert content_word("On the Nature of Code") == "nature"


def test_content_word_skips_short_words():
    """Two-letter words are not content, regardless of the stopword list."""
    assert content_word("AI in Practice") == "practice"


def test_content_word_falls_back_when_nothing_qualifies():
    assert content_word("", default="untitled") == "untitled"
    assert content_word("a of the", default="untitled") == "untitled"
    assert content_word(None, default="x") == "x"


def test_stopwords_are_lowercase_so_the_lookup_can_match():
    """`content_word` lowercases before testing membership. A capitalised
    entry in the set would simply never fire, and the key would silently gain
    a noise word."""
    assert all(w == w.lower() for w in STOPWORDS)


# --------------------------------------------------------------------------
# compose -- the key itself
# --------------------------------------------------------------------------

def test_compose_shape():
    assert compose("Davis", 2027, "Cheap Code") == "davis2027cheap"


@pytest.mark.parametrize("lead, year, title", [
    ("Davis", 2027, "Cheap Code"),
    ("  Davis  ", 2027, "  Cheap Code  "),
    ("DAVIS", 2027, "CHEAP CODE"),
    ("Davis", "2027", "Cheap Code"),
])
def test_compose_is_stable_under_irrelevant_variation(lead: str, year: object, title: str) -> None:
    """Whitespace, case and int-versus-str year must not move the key. The
    packet joins on it; a key that moves loses the record's page cache and its
    corresponding-author annotation, silently."""
    assert compose(lead, year, title) == "davis2027cheap"


@pytest.mark.parametrize("lead, year, title", [
    ("Smith", 2027, "Cheap Code"),
    ("Davis", 2026, "Cheap Code"),
    ("Davis", 2027, "Expensive Hardware"),
])
def test_compose_distinguishes_what_should_differ(lead: str, year: object, title: str) -> None:
    assert compose(lead, year, title) != "davis2027cheap"


def test_compose_marks_a_missing_lead_rather_than_inventing_one():
    """REGRESSION. Site-only records were keyed with an EMPTY author list,
    producing keys like `anon2026identity`. They looked like ordinary keys and
    would have joined nothing in the packet.

    `anon` is the right output for an empty lead -- better a visible marker
    than a plausible wrong key -- so this pins it as a deliberate SMELL, and
    `test_records.py` asserts no record in the profile actually carries one.
    """
    assert compose("", 2026, "Identity-Based Signing").startswith("anon")
    assert compose(None, 2026, "Identity-Based Signing").startswith("anon")


def test_compose_marks_a_missing_year():
    assert "nd" in compose("Davis", None, "Cheap Code")


@given(st.text(), st.integers(min_value=1900, max_value=2100), st.text())
def test_compose_output_is_always_a_safe_filename_stem(lead: str, year: object, title: str) -> None:
    out = compose(lead, year, title)
    assert out and all(c.islower() or c.isdigit() for c in out), out
