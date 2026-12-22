"""The names for every shape this pipeline passes around.

Named `_schema` rather than `_types` because Python 3.14 ships a BUILT-IN
`_types` module, which shadowed this one: every import resolved to the C
module and failed with "cannot import name ... (unknown location)".

Two jobs, and the second is the reason this file exists at all.

**Names for primitives.** A record key, a person key, a venue key, a website id
and a CV id are all `str`, and the pipeline joins on them constantly. Passing
them as bare `str` means the type checker cannot tell a `SiteId` from a `CvId`
-- and those two are INDEPENDENT positional numberings, so `W-27` on the
website and `W-27` in the CV are unrelated works. A draft of
`test_records.py` compared one against the other and "found" 56 split works,
every one spurious. With distinct names that draft would not have type-checked.

**A typed surface over YAML.** `yaml.safe_load` returns `Any`, which silently
infects everything downstream: 1149 of this project's 1215 strict-mode findings
were "unknown type" propagating out of a loader. Worse than the noise is what
`Any` permits -- `rec["venu_display"]` is a KeyError at runtime and invisible
beforehand, and a typo in a field name is exactly the defect class that has
cost this project a duplicate patent, 71 venue acronyms and six CERIAS posters.

The record types are `total=False` on purpose. These describe hand-editable
YAML where most fields are genuinely optional: a patent has no venue, an
accepted-but-unpaginated paper has no pages, and a journal issue number exists
only if the journal assigned one. What is NOT optional is listed in `REQUIRED`
and checked by `test_records.py` against the live tree, because a required
field is a claim about data rather than about shape.
"""

from __future__ import annotations

import pathlib
from typing import Any, Literal, NewType, TypedDict, cast

import yaml

# --------------------------------------------------------------------------
# domain primitives -- all `str` underneath, none interchangeable
# --------------------------------------------------------------------------

RecordKey = NewType("RecordKey", str)
"""A record's stable slug: `davis2027cheap`. Derived from first-author surname,
year and first content word. The tenure packet joins its page cache and
corresponding-author map on this, so it must not move."""

PersonKey = NewType("PersonKey", str)
"""A roster key: `davis-jc`. One per human, whatever spelling a given work used."""

VenueKey = NewType("VenueKey", str)
"""A venue registry key: `icse`. NOT a display string -- the website once
stored a display string in this slot and the exporter silently dropped it."""

SiteId = NewType("SiteId", str)
"""The website's positional id: `C-14`. Positional means it RENUMBERS when a
work is added, which is why editorial decisions must not be keyed on it."""

CvId = NewType("CvId", str)
"""The CV's positional id: `C-14`. Independent of `SiteId` despite the identical
shape -- the same string denotes different works in the two sources."""

NormTitle = NewType("NormTitle", str)
"""A title reduced for comparison by `_titles.norm_title`. Not reversible, and
not for display."""

Year = NewType("Year", int)
"""A four-digit publication year. An `int`, because the CV's venue tag derives
its `'YY` suffix arithmetically and a string would let `"2026"` through."""

# The closed vocabulary of publication types. Open-coded strings let a typo
# become a silent reclassification: the CV exporter files an unknown type under
# "Technical reports" rather than erroring, so `type: conferance` would quietly
# move a paper.
PublicationType = Literal[
    "conference", "journal", "workshop", "report", "book", "chapter",
    "patent", "poster", "magazine",
]

SupervisionRelationship = Literal["advisee", "committee"]
"""Chair versus committee member. Losing this distinction once put another
advisor's student's thesis on the publications page as a Davis-advised one."""


# --------------------------------------------------------------------------
# record shapes
# --------------------------------------------------------------------------

class Author(TypedDict, total=False):
    """One author slot on one work.

    `name` is the spelling used ON THIS WORK and is a fact about the
    publication, not about the person: the CV credits "P. Amusuo" on some
    papers and "P.C. Amusuo" on others, and no renderer can invent which.
    """
    person: PersonKey
    name: str
    role: str
    equal_contribution: bool
    unresolved_name: str


class Publication(TypedDict, total=False):
    key: RecordKey
    type: PublicationType
    title: str
    title_tex: str
    authors: list[Author]
    authors_raw: str
    year: Year
    venue: VenueKey
    venue_display: str
    venue_display_site: str
    venue_name: str
    venue_short: str
    venue_track: str
    acceptance_rate: str
    acceptance_ratio: str
    pages: str
    page_range: str
    volume: str
    number: str
    doi: str
    paper_url: str
    slides: str
    links: dict[str, str]
    award: str
    eprint: str
    eprint_archive: str
    patent_number: str
    patent_number_digits: str
    patent_status: str
    patent_granted: str
    publisher: str
    editors: str
    book_title: str
    why: str
    _site_id: SiteId
    _cv_id: CvId
    _newer_on_site: bool


class Grant(TypedDict, total=False):
    key: RecordKey
    title: str
    sponsor: str
    number: str
    role: str
    start_year: Year
    end_year: Year
    url: str
    category: str
    amount_total: str
    amount_institution: str
    amount_own: str


class Person(TypedDict, total=False):
    key: PersonKey
    full_name: str
    role: str
    spellings: list[str]


class VenueYear(TypedDict, total=False):
    full_name: str
    works: list[str]
    acceptance_rate: str
    acceptance_ratio: str


class Venue(TypedDict, total=False):
    key: VenueKey
    names: list[str]
    short: str
    sections: list[str]
    years: dict[int, VenueYear]


class OmitEntry(TypedDict, total=False):
    """One editorial omission, keyed by record key."""
    key: RecordKey
    why: str


class RetiredEntry(TypedDict, total=False):
    """One website row retired because a peer-reviewed version supersedes it.

    Keyed by SITE id, legitimately: the row is not derived from a record, so
    nothing can renumber it. Anything here is a row the SSOT does not own.
    """
    id: SiteId
    why: str


class EditorialOverlay(TypedDict, total=False):
    schema_version: int
    omit: list[OmitEntry]
    retired_site_ids: list[RetiredEntry]


# Fields no record of a given type may omit. Shape is `total=False` because the
# YAML is hand-editable; these are the claims the exporters actually rely on,
# enforced against the live tree rather than by the checker.
REQUIRED: dict[str, tuple[str, ...]] = {
    "publication": ("key", "type", "title", "authors"),
    "grant": ("key", "title", "sponsor"),
    "person": ("key",),
    "venue": ("key", "names"),
}


# --------------------------------------------------------------------------
# a typed surface over YAML
# --------------------------------------------------------------------------

def _load(path: pathlib.Path) -> object:
    """Raw parse. The only `yaml.safe_load` the generator should contain, so
    there is exactly one place where `Any` enters and one place to narrow it."""
    return yaml.safe_load(path.read_text())


def load_mapping(path: pathlib.Path) -> dict[str, Any]:
    """A YAML document that must be a mapping.

    The check is not pedantry: an empty or truncated file parses to `None`, and
    `None["publications"]` is a TypeError three frames away from the file that
    caused it.
    """
    doc = _load(path)
    if not isinstance(doc, dict):
        raise SystemExit(f"{path}: expected a YAML mapping, got {type(doc).__name__}")
    return cast("dict[str, Any]", doc)


def load_publication(path: pathlib.Path) -> Publication:
    return cast("Publication", load_mapping(path))


def load_grant(path: pathlib.Path) -> Grant:
    return cast("Grant", load_mapping(path))


def load_roster(path: pathlib.Path) -> dict[PersonKey, Person]:
    doc = load_mapping(path)
    people = doc.get("people")
    if not isinstance(people, dict):
        raise SystemExit(f"{path}: no `people:` mapping")
    return cast("dict[PersonKey, Person]", people)


def load_venues(path: pathlib.Path) -> dict[VenueKey, Venue]:
    doc = load_mapping(path)
    venues = doc.get("venues")
    if not isinstance(venues, dict):
        raise SystemExit(f"{path}: no `venues:` mapping")
    return cast("dict[VenueKey, Venue]", venues)


def load_records(directory: pathlib.Path) -> list[Publication]:
    """Every publication record in a directory, in key order.

    Sorted rather than glob-ordered: the CV exporter's entry numbering is
    positional, so an unordered read makes the output depend on the
    filesystem.
    """
    return [load_publication(f) for f in sorted(directory.glob("*.yaml"))]


def load_overlay(path: pathlib.Path) -> EditorialOverlay:
    """The editorial overlay -- deliberate omissions and retirements.

    A missing file is a HARD failure at the call site rather than an empty
    default: silently publishing works someone chose to hide is the exact
    failure this file prevents.
    """
    return cast("EditorialOverlay", load_mapping(path))
