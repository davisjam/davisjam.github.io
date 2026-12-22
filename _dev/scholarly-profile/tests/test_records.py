"""The records themselves -- every file under `profiles/davisjam/`.

These run against the LIVE records rather than fixtures, deliberately. The
records are hand-editable by design (a correction belongs in the record, not
in a title-corrections table forever), so the thing worth checking is the real
tree, not a sample of it. A fixture here would pass while the published data
was broken.

What this file does NOT do is check content -- whether a title is right is a
human judgement and belongs in the reconciliation report. It checks the
structural claims the exporters rely on and would otherwise discover by
emitting something wrong: that a key is unique, that a reference resolves,
that a closed vocabulary stayed closed.
"""

from __future__ import annotations

import collections
import pathlib

import pytest

from conftest import PROFILE
from _schema import (ActivityRecord, Grant, Publication, load_activity,
                     load_grant, load_mapping, load_publication, load_roster,
                     load_venues)

# Every record type the migrations emit, and the directory it lands in.
# A new directory with no entry here fails `test_every_record_dir_is_known`,
# which is the point: an unknown directory is one no exporter reads.
RECORD_DIRS = {
    "publications": "publication",
    "grants": "grant",
    "talks": "talk",
    "teaching": "course",
    "awards": "award",
    "impact": "impact",
    "supervision": ("supervision", "mentoring"),
}

# Publication types the CV's section map knows. `SECTION_OF` in the CV
# exporter falls back to "R" for anything else, which means a new type would
# be silently filed under reports rather than erroring.
#
# Derived from the exporter's own section map rather than retyped, so adding a
# type there cannot leave this set stale -- the first draft of this test
# hardcoded twelve types, omitted `magazine`, and failed three real records
# (the CV's "Refereed Magazine Articles" section) as though the DATA were
# wrong. A closed vocabulary is only useful if it is closed over the same
# thing the code is.
def _publication_types() -> set[str]:
    import cv_tex as cv_exporter
    return set(cv_exporter.SECTION_OF)


PUBLICATION_TYPES = _publication_types()


# The three shapes the seven directories hold. One alias rather than seven
# types because the kind-generic tests below assert what all three SHARE -- a
# key that matches the filename, no key invented from an empty lead, some date
# -- and those are the invariants a NEW record directory would also have to
# satisfy. Per-kind claims are made against `Publication` directly, below.
AnyRecord = Publication | Grant | ActivityRecord


def _record(kind: str, path: pathlib.Path) -> AnyRecord:
    """The right loader for a record directory.

    Dispatched rather than one generic read, because `relationship` and `type`
    are the fields `test_supervision_relationship_is_chair_or_member` pins and
    they only carry their closed vocabularies on `ActivityRecord`.
    """
    if kind == "publications":
        return load_publication(path)
    if kind == "grants":
        return load_grant(path)
    return load_activity(path)


def _records(kind: str) -> list[tuple[pathlib.Path, AnyRecord]]:
    d = PROFILE / kind / "public"
    return [(f, _record(kind, f)) for f in sorted(d.glob("*.yaml"))] if d.is_dir() else []


def _publications() -> list[tuple[pathlib.Path, Publication]]:
    """The publication records, typed as publications.

    Separate from `_records("publications")` so the tests below can read
    `patent_number`, `_cv_id` and the rest -- fields no other record kind has,
    and which the union would read as `Any`.
    """
    d = PROFILE / "publications" / "public"
    return [(f, load_publication(f)) for f in sorted(d.glob("*.yaml"))] if d.is_dir() else []


ALL_RECORDS = [(k, f, r) for k in RECORD_DIRS for f, r in _records(k)]
PUBLICATIONS = _publications()


def test_the_profile_is_not_empty() -> None:
    """Guards every parametrised test below: a glob that matches nothing makes
    them all vacuously pass, which is how a coverage check reports green on an
    empty tree."""
    assert len(ALL_RECORDS) > 250, len(ALL_RECORDS)
    assert len(PUBLICATIONS) > 140, len(PUBLICATIONS)


def test_every_record_dir_is_known() -> None:
    dirs = {d.name for d in PROFILE.iterdir()
            if d.is_dir() and any(d.glob("*/*.yaml"))}
    unknown = dirs - set(RECORD_DIRS) - {"people", "venues"}
    assert not unknown, f"record dirs no exporter reads: {unknown}"


# --------------------------------------------------------------------------
# keys -- the join the packet depends on
# --------------------------------------------------------------------------

@pytest.mark.parametrize("kind, path, rec", ALL_RECORDS,
                         ids=[f"{k}/{f.stem}" for k, f, _ in ALL_RECORDS])
def test_key_matches_filename(kind: str, path: pathlib.Path, rec: AnyRecord) -> None:
    """The exporters look records up by key and the migrations write them by
    key. If the two disagree, a hand-edit to one and not the other produces a
    record that is present on disk and absent from every output."""
    assert rec.get("key") == path.stem, f"{path.name} holds key {rec.get('key')!r}"


@pytest.mark.parametrize("kind", sorted(RECORD_DIRS))
def test_keys_are_unique_within_a_type(kind: str) -> None:
    keys = [r["key"] for _, r in _records(kind) if "key" in r]
    dupes = [k for k, n in collections.Counter(keys).items() if n > 1]
    assert not dupes, f"{kind}: duplicate keys {dupes}"


def test_no_record_carries_an_anon_key() -> None:
    """REGRESSION. Site-only publications were keyed from an EMPTY author
    list, yielding `anon2026identity` and friends -- keys that look ordinary
    and join to nothing in the packet's page cache.

    `compose` returning `anon` for an empty lead is correct and pinned in
    test_identity; what must never happen is a record REACHING the profile
    with one. This is the assertion that would have caught it, and it is cheap
    because it reads the real tree.
    """
    bad = [f"{k}/{r['key']}" for k, _, r in ALL_RECORDS
           if "key" in r and str(r["key"]).startswith("anon")]
    assert not bad, f"records keyed from an empty lead: {bad}"


def _date_of(rec: AnyRecord) -> object:
    """Records date themselves differently by type and that is correct: a
    paper has a `year`, a grant has a PERIOD, a talk has a `when`. Only the
    presence of some date is a shared invariant."""
    return rec.get("year") or rec.get("start_year") or rec.get("when") or rec.get("end_year")


@pytest.mark.parametrize("kind", sorted(RECORD_DIRS))
def test_records_carry_a_date(kind: str) -> None:
    r"""Undated records sort last or get dropped by any date-ordered view, and
    `compose` gives them an `nd` key that collides with the next undated work
    by the same sponsor or author.

    The ceiling is 0, and the history of that number is the point. It was 4,
    for the Google / Intel / OpenAI / Socket grants, recorded as "no dates in
    either source, a data task". That was wrong. The CV carries all four as
    `\AnnualReviewHighlight{2023}{2023}`, and the ingest lost them: `clean()`
    concatenated the macro's two arguments into the 8-digit run "20232023",
    which no four-digit-year regex can match.

    So the accommodation I added for a supposed data gap was concealing a
    parser bug, and would have gone on concealing it -- a ceiling set to the
    current count always passes. Ceilings above zero need a reason that has
    been CHECKED, not assumed; this one is now 0 because the cause was found
    and fixed.
    """
    if kind == "impact":
        pytest.skip("impact statements are undated by nature -- "
                    "a CVE count or a press mention is not an event")
    ceiling = 0
    # `.get("key", "")` rather than `r["key"]`: narrowing on key presence here
    # would DROP a keyless undated record from the count, which is the one
    # thing this ceiling must not do. A keyless record is caught by
    # `test_key_matches_filename`, and would report here as `''`.
    undated = sorted(r.get("key", "") for _, r in _records(kind) if not _date_of(r))
    assert len(undated) <= ceiling, f"{kind}: {len(undated)} undated: {undated}"


# --------------------------------------------------------------------------
# publications -- the records with the most exporters reading them
# --------------------------------------------------------------------------

@pytest.mark.parametrize("path, rec", PUBLICATIONS, ids=[f.stem for f, _ in PUBLICATIONS])
def test_publication_has_the_fields_every_exporter_reads(path: pathlib.Path, rec: Publication) -> None:
    for field in ("key", "type", "title", "authors"):
        assert rec.get(field), f"{path.name}: missing {field}"


@pytest.mark.parametrize("path, rec", PUBLICATIONS, ids=[f.stem for f, _ in PUBLICATIONS])
def test_publication_type_is_in_the_closed_set(path: pathlib.Path, rec: Publication) -> None:
    """An unrecognised type does not error -- the CV exporter files it under
    reports. So the vocabulary is closed here instead.

    Still a real check with `type` declared as a `Literal`: `load_publication`
    casts without validating, so the Literal is a claim about the shape and
    this is the claim about the 146 files on disk. The two are different
    propositions, which is the whole reason `REQUIRED` and the TypedDicts both
    exist.
    """
    assert "type" in rec, f"{path.name}: no type"
    assert rec["type"] in PUBLICATION_TYPES, f"{path.name}: type {rec['type']!r}"


@pytest.mark.parametrize("path, rec", PUBLICATIONS, ids=[f.stem for f, _ in PUBLICATIONS])
def test_publication_authors_are_named(path: pathlib.Path, rec: Publication) -> None:
    """Every author slot carries a display name. The patents arrived with bare
    surnames and no initials, which is how that defect looked on disk."""
    # Asserted rather than defaulted to `[]`: an absent `authors` would make
    # the loop body never run and this test pass vacuously, which is worse
    # than the KeyError it replaces.
    assert "authors" in rec, f"{path.name}: no authors"
    for i, a in enumerate(rec["authors"]):
        assert isinstance(a, dict), f"{path.name}: author {i} is not a mapping"
        assert a.get("name"), f"{path.name}: author {i} has no name"


@pytest.mark.parametrize("path, rec", PUBLICATIONS, ids=[f.stem for f, _ in PUBLICATIONS])
def test_publication_year_is_plausible(path: pathlib.Path, rec: Publication) -> None:
    # Bound rather than re-indexed: `.get(...) is None` covers both an absent
    # key and an explicit null, and `rec["year"] is None` after an `in` guard
    # is `reportUnnecessaryComparison` -- the checker would have made the
    # explicit-null half of this skip unwritable.
    year = rec.get("year")
    if year is None:
        pytest.skip("no year; counted by the coverage floor, not pinned here")
    # `Year` is declared `int`, but `load_publication` casts without checking,
    # so a `year: "2026"` in the YAML reaches here as a str. This is the check
    # that the declaration is true of the data.
    assert isinstance(year, int), f"{path.name}: year is {type(year)}"
    assert 1990 <= year <= 2035, f"{path.name}: year {year}"


def test_no_two_records_describe_the_same_patent() -> None:
    """REGRESSION, and the defect this whole test file paid for on its first
    run. US 11,023,341 B2 existed TWICE: the CV ends its title
    "Tolerance-to-Storage-Failure(s)", the website ends it "Tolerance to
    Hardware Failures", and the migration's site-only filter joined on title
    alone -- so one patent passed as two records and reached the CV pushed to
    Overleaf as two consecutive \\PatentEntry lines.

    A patent number is a globally unique identifier; two records sharing one
    are the same patent regardless of how the titles are worded.
    """
    seen: dict[str, list[str]] = collections.defaultdict(list)
    for _, r in PUBLICATIONS:
        if r.get("type") != "patent":
            continue
        digits = "".join(c for c in str(r.get("patent_number") or "") if c.isdigit())
        if digits:
            seen[digits].append(r.get("key", ""))
    dupes = {n: ks for n, ks in seen.items() if len(ks) > 1}
    assert not dupes, f"one patent held by several records: {dupes}"


# No general "same work split in two" check is possible from the ids alone:
# `_site_id` and `_cv_id` are INDEPENDENT positional numberings, so W-27 on the
# website and W-27 in the CV are unrelated works. A first draft of this file
# compared one against the other and "found" 56 splits, every one spurious. The
# patent check above works precisely because a patent number is not positional.


def test_site_and_cv_ids_are_unique_where_present() -> None:
    """`_site_id` and `_cv_id` are how a record maps back to its row in the
    website data and its positional number in the CV. Two records claiming one
    id means one of them is dropped at export, in whichever order the glob
    happens to return."""
    for field in ("_site_id", "_cv_id"):
        seen = collections.Counter(r.get(field) for _, r in PUBLICATIONS if r.get(field))
        dupes = [k for k, n in seen.items() if n > 1]
        assert not dupes, f"duplicate {field}: {dupes}"


# --------------------------------------------------------------------------
# cross-references -- the reason a registry exists
# --------------------------------------------------------------------------

def test_every_venue_reference_resolves() -> None:
    """A `venue` that is not in the registry gets no tier, no acceptance rate
    and no full name in the CV -- it renders as a blank, which reads as "not
    published anywhere" rather than as an error."""
    reg = load_venues(PROFILE / "venues" / "public" / "registry.yaml")
    # Bound by the filter rather than guarded by `in`: the original tested
    # TRUTHINESS, so a record carrying `venue: null` is skipped and not
    # reported as unregistered. An `in` guard would change that.
    missing = sorted({v for _, r in PUBLICATIONS
                      if (v := r.get("venue", "")) and v not in reg})
    assert not missing, f"venues absent from the registry: {missing}"


def test_every_person_reference_resolves() -> None:
    """An author `person` key that is not in the roster cannot be marked as a
    mentee in the CV or annotated in the packet. It fails open -- the author
    simply renders unmarked -- so nothing surfaces it but this."""
    roster = load_roster(PROFILE / "people" / "public" / "roster.yaml")
    # `.get("authors", [])` is safe here where it would be vacuous in
    # `test_publication_authors_are_named`: a record with no authors carries no
    # person keys, so skipping it cannot weaken a claim ABOUT person keys.
    missing = collections.Counter(
        p for _, r in PUBLICATIONS for a in r.get("authors", [])
        if (p := a.get("person", "")) and p not in roster)
    assert not missing, f"author keys absent from the roster: {dict(missing)}"


def test_supervision_relationship_is_chair_or_member() -> None:
    """REGRESSION. The advisee-versus-committee-member distinction was lost
    because the extractor read `\\NewPart` and not `\\NewSubPart`, which put
    another advisor's student's thesis on the publications page as though it
    were a Davis-advised thesis.

    The fact now comes from the CV subheading. Pinning the closed vocabulary
    means a third value -- or a silent None -- fails here rather than in the
    rendered CV.
    """
    recs = [r for _, r in _records("supervision")]
    assert recs, "no supervision records"
    vals = collections.Counter(r.get("relationship") for r in recs
                               if r.get("type") == "supervision")
    assert set(vals) <= {"advisee", "committee"}, f"relationship values: {dict(vals)}"
    assert vals.get("advisee"), "no advisee records -- the subsection walk broke"


def test_no_two_records_describe_the_same_work_under_variant_titles() -> None:
    """REGRESSION. The site-only filter is keyed by (title, section), so a work
    that MOVED sections -- a preprint the CV now lists as an accepted paper --
    slipped through and became a second record. Seven did, each a duplicate of
    a CV entry under a variant title, which grew the regenerated CV by seven
    entries and a page.

    An exact normalised-title match is now blocked mechanically. The variants
    that differ by a word or a typo ("Neural Network"/"Neural Networks",
    "Re-Identication"/"Re-Identification", "via"/"with") cannot be matched
    mechanically without the fuzzy matching this pipeline refuses, so they are
    resolved in `title-aliases.yaml` by a human and this test pins the RESULT:
    at most one site-only record, and that one genuinely absent from the CV.

    A rising count here means either a real new website-only work -- add it to
    the CV -- or an alias that has gone stale, which happens when the CV is
    retitled, because an alias is DIRECTIONAL (cv_title -> site_title) and a
    stale direction silently stops firing.
    """
    site_only = [r for _, r in PUBLICATIONS if not r.get("_cv_id")]
    assert len(site_only) <= 1, (
        "site-only records, each a candidate duplicate: "
        + ", ".join(f"{r.get('key', '')} ({r.get('_site_id')})" for r in site_only))


def _alias_pairs() -> list[dict[str, object]]:
    """The `same_work` entries of `publications/title-aliases.yaml`.

    `dict[str, object]` rather than a TypedDict: `_schema.py` names no shape
    for this document (`migrate/publications.py` reads it through
    `load_mapping`), and `object` forces every read below to narrow instead of
    letting an unknown field pass as `Any`. A declared shape would have to
    spell `canonical_title` as `Literal["cv", "site"]`, which is exactly the
    pair the test two functions down exists to catch a departure from -- the
    Literal would make that assertion read as always-true.
    """
    path = PROFILE / "publications" / "title-aliases.yaml"
    pairs: list[dict[str, object]] = load_mapping(path).get("same_work") or []
    return pairs


def test_every_title_alias_is_confirmed_by_a_human() -> None:
    """The pipeline refuses fuzzy matching, so retitled works are CURATED: the
    near-miss detector proposes, a human confirms, the decision is recorded.
    An unconfirmed pair stays two records by design -- so an unconfirmed entry
    is unfinished work, not a resting state, and each must say WHO confirmed it
    and on what evidence."""
    pairs = _alias_pairs()
    assert pairs, "no alias pairs -- the file or its schema moved"
    unconfirmed = [e["cv_id"] for e in pairs if not e.get("confirmed")]
    assert not unconfirmed, f"alias pairs awaiting confirmation: {unconfirmed}"
    unattributed = [e["cv_id"] for e in pairs if not str(e.get("confirmed_by") or "").strip()]
    assert not unattributed, f"confirmed with no evidence recorded: {unattributed}"


def test_every_alias_declares_which_title_is_canonical() -> None:
    """REGRESSION. `canonical_title` was DEFAULTED to "site" for pairs where it
    had not been set, and the default silently reverted a retitle the user had
    confirmed: J-1 went back to the preprint's "AI Safety in the Eyes of the
    Downstream Developer" over the published "AI failures in the eyes of the
    downstream developer".

    Which spelling is canonical is a human ruling, the same as whether the two
    are one work, so it has to be STATED. A default is a ruling nobody made.
    """
    pairs = _alias_pairs()
    assert pairs, "no alias pairs -- the file or its schema moved"
    undeclared = [e["cv_id"] for e in pairs
                  if e.get("canonical_title") not in ("cv", "site")]
    assert not undeclared, (
        f"alias pairs with no canonical_title ruling: {undeclared} -- "
        f"declare 'cv' or 'site' rather than letting a default decide")
