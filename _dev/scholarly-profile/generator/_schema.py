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

**A typed surface over YAML.** Not because `yaml.safe_load` returns `Any` --
measured, an explicitly declared `Any` is SILENT under strict mode, so
`load_mapping -> dict[str, Any]` is already a complete stop. What the strict
findings actually trace to is the project's own bare `dict` / `list[dict]`
annotations, which make every `.get` a `dict[Unknown, Unknown].get`, and
`Unknown` propagates where `Any` does not. See
`docs/type-system-design.md` §0.

The reason to name the shapes anyway is what `Any` PERMITS:
`rec["venu_display"]` is a KeyError at runtime and invisible beforehand, and a
typo in a field name is the defect class that has cost this project a duplicate
patent, 71 venue acronyms and six CERIAS posters.

One honest limit, MEASURED (dispatch G9, pyright 1.1.409) rather than assumed:
a TypedDict catches that typo on `rec["typo"]` but NOT on `rec.get("typo")`,
which yields `Any | None` and reports nothing -- for a single TypedDict and a
union alike. So the catch belongs to the `if "field" in rec:`-plus-subscript
form alone, and `.get` buys ergonomics only. An earlier draft of this docstring
claimed it for the whole surface, which is the kind of overstatement that is
worst in the module defining the project's shapes.

The record types are `total=False` on purpose. These describe hand-editable
YAML where most fields are genuinely optional: a patent has no venue, an
accepted-but-unpaginated paper has no pages, and a journal issue number exists
only if the journal assigned one. What is NOT optional is listed in `REQUIRED`
and checked by `test_records.py` against the live tree, because a required
field is a claim about data rather than about shape.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any, Literal, NewType, TypedDict, cast, get_args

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

    `role`, by contrast, lives on the PERSON and is overridden here only when a
    work really differs. Measured: of 294 people, 289 carry one role across
    every paper, and the 5 that vary look like CV slips rather than real
    changes -- `P. Jajal` is a mentee on 9 papers and a collaborator on 1. So
    the roster holds the role, this field may override it, and those 5 are
    review items rather than schema pressure.
    """
    person: PersonKey
    name: str
    role: str
    equal_contribution: bool
    unresolved_name: str


class Publication(TypedDict, total=False):
    """One record per work, and every field is a fact ABOUT THE WORK.

    Shaped against all three existing sources rather than designed in the
    abstract -- 139 CV entries, 142 website records, 120 bib entries,
    reconciled to 170 distinct works.

    Two kinds of thing are deliberately absent. A claim about how the work
    serves a NARRATIVE -- `projects`, `role_in_project`, `program_notes`,
    `cluster`, `program_titles`, which 79 of the 142 website rows carry and
    `SiteRefPublication` therefore still declares -- is editorial: it changes
    when the narrative is re-argued and it means nothing to the CV or the
    packet, so it lives in `website/programs/<id>.yaml`, which owns the
    programme definition and its membership list. Anything CONFIDENTIAL lives
    in a `private/` overlay.

    Three more absences are retirements rather than relocations. `section` and
    `not_yet_in_cv` were both workarounds for having no stable key, and `key`
    retires them. `tier` has no single value to hold: a venue carries
    assignments from several named schemes with different disclosure status
    (`core2026` public, `purdue` private), so an exporter names the scheme it
    consumes instead -- see `TieringScheme`.

    `[C-N]` is not a field either. The CV numbers works positionally
    (`\\begin{enumerate}[label={[C-\\arabic*]}]`), so `C-1` is whichever paper
    currently sits first and EVERY conference paper renumbers when one is
    added; the website's ids are a frozen snapshot of those positions and
    already drift. The entry number is therefore DERIVED by the CV exporter at
    render time, and `key` never moves.
    """
    key: RecordKey
    type: PublicationType
    title: str
    title_tex: str
    # ORDERED, and the order is a fact about the work. Person keys rather than
    # a formatted string because three renderings are required from one fact --
    # the CV underlines mentees and bolds Davis, the website bolds Davis and
    # nothing else, the packet adds superscript G/U and `#` for advisors -- and
    # a formatted string can produce exactly one of them. The CV is the only
    # current source that encodes roles at all, which is why migration runs
    # CV -> records.
    authors: list[Author]
    authors_raw: str
    year: Year
    # A key into the venue registry, never a display string. The acceptance
    # rate for a venue-year was retyped on every sibling paper; holding it once
    # per venue-year made a new check possible, and across 126 works there are
    # no disagreements -- which is only knowable once the fact has one home.
    venue: VenueKey
    venue_display: str
    venue_display_site: str
    venue_name: str
    venue_short: str
    venue_track: str
    # Both: conference and workshop works, CV-only, 74 works.
    acceptance_rate: str
    acceptance_ratio: str
    # Both: most types, from the CV plus 32 of the bib entries.
    pages: str
    page_range: str
    # Both: journal and magazine works, CV-only.
    volume: str
    number: str
    # NONE of the three sources carries a DOI -- it is fetched at packet build.
    # Which is the migration's whole argument: no source is a superset, so a
    # fact added to one is absent from the others until someone retypes it.
    doi: str
    # All three: any type, website-only -- 119 URLs and 5 decks.
    paper_url: str
    slides: str
    links: dict[str, str]
    # Any type; the CV (8 works) and the website (6), overlapping partially.
    award: str
    eprint: str
    eprint_archive: str
    # All four: patents only, from the website and the CV.
    patent_number: str
    patent_number_digits: str
    patent_status: str
    patent_granted: str
    # All three: book and book-chapter works, CV-only.
    publisher: str
    editors: str
    book_title: str
    why: str
    # Underscored because they are PROVENANCE, not facts about the work: which
    # source row this record was built from, so a reviewer can walk the
    # derivation back. Positional and therefore unsafe to key anything on.
    _site_id: SiteId
    _cv_id: CvId
    _newer_on_site: bool


class Grant(TypedDict, total=False):
    """One grant record, as `migrate/grants.py` writes it.

    Rebuilt from the 27 live records rather than from the first draft, which
    declared `amount_total` / `amount_institution` / `amount_own` -- three
    fields that occur in no record anywhere. The money the CV actually records
    is `total_usd` / `institution_share_usd` / `my_share_usd`, all INTEGER
    dollars, and the website deliberately publishes none of them.
    """
    key: RecordKey
    title: str
    sponsor: str
    sponsor_short: str
    number: str
    role: str
    personnel: str
    category: Literal["education", "research"]
    start_year: Year
    end_year: Year
    total_usd: int
    institution_share_usd: int
    my_share_usd: int
    amount_usd: int
    projects: list[str]
    url: str
    gift_kind: str
    _site_id: SiteId
    # Site-only rows -- a reference grant with no CV counterpart. Zero today
    # (all 27 matched), so these three are the migration's declared shape
    # rather than a measured one.
    _site_only: bool
    year: Year
    amount: int


class PersonSupervision(TypedDict, total=False):
    """The CV supervision entry a roster person was derived from.

    `subsection` is kept because it is the EVIDENCE for `relationship`: chair
    versus member is read off the CV subheading, and keeping the subheading
    lets a reviewer check the derivation rather than trust it.
    """
    degree: str
    when: str
    subsection: str


class Person(TypedDict, total=False):
    """A roster entry AS PERSISTED in `people/public/roster.yaml`.

    Measured over the 308 live entries: `key`, `spellings`, `role` and `works`
    at 308/308; `full_name` 73, `degree_level` 68, `relationship` 30,
    `supervision` 30, `merged_from` 12, `note` 9. The earlier shape declared
    only four fields and described neither the persisted record nor the
    in-flight one -- see `RosterPerson`.
    """
    key: PersonKey
    full_name: str
    role: str
    spellings: list[str]
    works: list[CvId]
    # G or U. The promotion packet marks a mentee author with that superscript
    # and cannot derive it from anything else.
    degree_level: Literal["G", "U"]
    relationship: SupervisionRelationship
    supervision: PersonSupervision
    merged_from: list[PersonKey]
    note: str


class RosterPerson(TypedDict, total=False):
    """A roster entry WHILE `ingest/roster.py` is still building it.

    Distinct from `Person` for one measured reason: the builder writes an
    explicit `role: None` and only fills `"collaborator"` in the final pass, so
    `role` is `str | None` here and `str` in the persisted shape. Two shapes
    under one name is how a pipeline ends up asserting a field is populated
    three stages before it is.

    `full_name` / `relationship` / `supervision` are `| None` for the same
    reason and from the same code: the merge step writes
    `base["relationship"] = base.get("relationship") or o.get("relationship")`,
    which lands an explicit `None` when neither key held one, and the final
    pass pops exactly those three back out. The persisted `Person` therefore
    never carries a null in them and this shape has to.
    """
    key: PersonKey
    full_name: str | None
    role: str | None
    spellings: list[str]
    works: list[CvId]
    degree_level: Literal["G", "U"]
    relationship: SupervisionRelationship | None
    supervision: PersonSupervision | None
    merged_from: list[PersonKey]
    note: str


class MergeProposal(TypedDict, total=False):
    """One proposed identity merge, PENDING REVIEW.

    `same_person` is deliberately a tri-state: `None` means nobody has decided,
    which is different from `False`. Collapsing the two would make an
    undecided pair read as refuted and silently stop proposing it.
    """
    keys: list[PersonKey]
    spellings: list[str]
    works: dict[PersonKey, list[CvId]]
    same_person: bool | None
    confidence: str
    evidence: list[str]
    decided_by: str
    confirmed_by: str


class RosterDocument(TypedDict, total=False):
    """The whole `roster.yaml`, not just its `people:` mapping.

    `load_roster` returns the mapping and DROPS the merge proposals, which is
    why `ingest/roster.py` re-reads the file with `load_mapping` to recover
    prior decisions. This is the type that covers both halves.
    """
    people: dict[PersonKey, Person]
    proposed_merges_PENDING_REVIEW: list[MergeProposal]


class RosterDraft(TypedDict, total=False):
    """The whole roster document WHILE `ingest/roster.py` is building it.

    The in-flight twin of `RosterDocument`, needed for the same reason
    `RosterPerson` is the in-flight twin of `Person`: `build()` returns people
    that still carry `role: None`, and `dict[PersonKey, RosterPerson]` is not
    assignable to `dict[PersonKey, Person]`. Naming the draft is what lets the
    builder stay honest without a `cast` in a stage file.
    """
    people: dict[PersonKey, RosterPerson]
    proposed_merges_PENDING_REVIEW: list[MergeProposal]


class VenueYear(TypedDict, total=False):
    full_name: str
    works: list[CvId]
    acceptance_rate: str
    acceptance_ratio: str


class Venue(TypedDict, total=False):
    """One venue, holding the facts every paper published there shares.

    The registry exists because those facts were retyped per paper: the
    acceptance rate for a venue-year appeared on every sibling work, so the
    same number had as many homes as it had papers and no check could compare
    them. One home per venue-year made the comparison possible --
    `VenueStatConflict` is its by-product.

    `names` is a LIST because a venue is spelled several ways across the CV,
    the website and the bib, and the registry is what joins them. There is no
    `tier` field: assignments come from several named schemes with different
    disclosure status (`core2026` public, `purdue` private), so an exporter
    names the scheme it consumes rather than reading a single blessed tier.
    """
    key: VenueKey
    names: list[str]
    # `str | None`, not `str`: all 74 live venues carry the slot and 14 carry
    # it as an explicit null -- a venue with no short tag in the CV.
    short: str | None
    sections: list[str]
    # Keyed by `Year`, matching `Publication.year`. Keyed by bare `int` the
    # registry could not be indexed with a publication's own year.
    years: dict[Year, VenueYear]


class VenueStatConflict(TypedDict, total=False):
    """Sibling papers at one venue-year quoting different acceptance stats, so
    at least one of them is wrong. The registry's whole by-product."""
    venue: VenueKey
    year: Year
    field: Literal["rate", "ratio"]
    values: list[str]
    works: list[CvId]


class VenueRegistry(TypedDict, total=False):
    """The whole `venues/public/registry.yaml`. `load_venues` returns only the
    `venues:` mapping and silently drops `stat_conflicts`."""
    venues: dict[VenueKey, Venue]
    stat_conflicts: list[VenueStatConflict]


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


class DuplicateDeclaration(TypedDict, total=False):
    """Two or more records that share a venue, a year and an author list.

    That signature is near-conclusive: the same people do not usually publish
    two different papers at one venue in one year. So an undeclared group is
    treated as a defect and this is where a group is accounted for.

    `resolution` is a CLOSED set rather than free text, because the states are
    not the same and a single "approved" flag would hide the difference:

        distinct-works   checked, and they really are two papers
        same-work        one paper entered twice; all but the survivor are
                         retired via `retired_cv_records`
        awaiting-ruling  a question nobody has answered yet

    An unresolved duplicate therefore stays greppable instead of being
    laundered into an allowlist that reads like a decision.

    `same-work` is the only resolution that makes a further claim the tests can
    check: it asserts a retirement EXISTS for every key but one. Declaring the
    verdict without performing the retirement would leave the CV still listing
    the work twice while the overlay said the question was settled -- the
    failure mode an allowlist invites, so the check closes it.
    """
    keys: list[RecordKey]
    resolution: str
    why: str


class RetiredCvRecord(TypedDict, total=False):
    """One record retired from the CV because its peer-reviewed version is
    already there. Keyed by RECORD KEY, and declared rather than deleted: the
    CV's blocks are generated FROM records ingested FROM the CV, so a hand
    deletion is undone by the next regeneration."""
    key: RecordKey
    successor: RecordKey
    why: str


class EditorialOverlay(TypedDict, total=False):
    """The deliberate exceptions, kept OUT of the records they apply to.

    A record says what a work is; this says what a human decided to do about
    one. Separating them is what makes the decision survive a re-migration --
    an `omit` flag living on a regenerated record is a decision the next run
    erases, and two works a human had hidden were in fact re-published exactly
    that way.
    """
    schema_version: int
    omit: list[OmitEntry]
    retired_site_ids: list[RetiredEntry]
    retired_cv_records: list[RetiredCvRecord]
    duplicate_declarations: list[DuplicateDeclaration]


ActivityType = Literal["talk", "course", "award", "impact", "supervision",
                       "mentoring"]
"""The closed vocabulary `migrate/activities.py`'s `KIND` table maps onto."""


class ActivityRecord(TypedDict, total=False):
    """Talks, teaching, awards, impact statements and supervision -- 150
    records across five directories, described by nothing until now.

    ONE shape rather than a five-way union, because the writer is a single
    loop over `act.items()`: a union would need a `cast` per branch, and a
    `cast` outside this file is banned. All five kinds carry
    `key`/`section`/`subsection`/`type` at 100%; the rest are per-kind.
    """
    key: RecordKey
    section: str
    subsection: str
    type: ActivityType
    title: str
    year: str
    organization: str
    course: str
    institution: str
    award: str
    detail: str
    # supervision / mentoring only
    who: str
    when: str
    degree: str
    person: PersonKey
    name: str
    # Present when `person` names nobody in the roster -- the record keeps the
    # raw spelling so the gap is visible rather than silently unresolved.
    unresolved_name: str
    relationship: SupervisionRelationship


# --------------------------------------------------------------------------
# the pinned website reference
#
# `profiles/<id>/_site-reference/{publications,funding}.yaml` -- the website
# data as it was BEFORE the cutover. One type covers both files because one
# loader reads both; the publication half and the grant half are disjoint.
# --------------------------------------------------------------------------

class SiteRefPublication(TypedDict, total=False):
    """One row of the pinned `_site-reference/publications.yaml` (142 rows).

    Measured: `id`/`type`/`title`/`authors` 142, `year` 130, `venue` 121,
    `paper_url` 119, `links` 100, `program_notes`/`projects`/`role_in_project`
    79, `cluster` 35. `authors` is ONE FLAT STRING here, not a list -- the
    website threw the author roles away, which is the whole reason the CV is
    the migration's source rather than this file.
    """
    id: SiteId
    type: str
    title: str
    authors: str
    year: Year
    venue: str
    paper_url: str
    slides: str
    links: dict[str, str]
    award: str
    awards: list[str]
    patent_number: str
    application_number: str
    cluster: str
    projects: list[str]
    program_notes: dict[str, str]
    program_titles: dict[str, str]
    role_in_project: dict[str, str]
    omit_from_page: bool
    not_yet_in_cv: bool


class SiteRefGrant(TypedDict, total=False):
    """One row of the pinned `_site-reference/funding.yaml` (24 rows).

    Note the date fields are `start`/`end` here and `start_year`/`end_year` on
    a `Grant` -- the exporter translates between them, and that translation is
    the reason both spellings must be nameable.
    """
    id: SiteId
    sponsor: str
    title: str
    role: str
    start: Year
    end: Year
    number: str
    url: str
    note: str
    kind: str
    projects: list[str]
    # Read by `migrate/grants.py` on the site-only path but absent from all 24
    # live reference rows -- declared so the read is expressible, not because
    # the data has them.
    year: Year
    amount: int


class SiteReference(TypedDict, total=False):
    """Either pinned reference document. `candidates` is present and null in
    the live publications file, which is why it is spelled `| None`."""
    schema_version: int
    publications: list[SiteRefPublication]
    candidates: list[SiteRefPublication] | None
    grants: list[SiteRefGrant]
    projects_legend: dict[str, str]


# --------------------------------------------------------------------------
# the build/*.json boundary
#
# A CLOSED contract, unlike the YAML: one in-repo producer per artifact, one
# or more in-repo consumers, no hand editing. `gate/coverage.py`'s FLOORS
# table is keyed on these field names as STRINGS, so a rename in a producer
# makes a floor count zero of something and still report a clean run.
# --------------------------------------------------------------------------

class CvRecord(TypedDict, total=False):
    """One row of `build/cv-records.json` (146 rows), from `ingest/cv_source.py`.

    `year` is 138/146: eight CV entries carry no parseable year at all, which
    is why neither this nor `Publication` marks it `Required[]`.
    """
    macro: str
    cv_id: CvId
    cv_section: str
    title: str
    authors: list[Author]
    year: Year
    venue: str
    venue_short: str
    pages: str
    acceptance_rate: str
    acceptance_ratio: str
    award: str
    patent_status: str
    editors: str
    book_title: str
    # Declared by `SIGNATURES` (BookEntry / BookChapterEntry) and extracted,
    # but carried no further -- see `docs/type-system-design.md` §7 finding 10.
    publisher: str
    note: str
    url: str


class CvActivity(TypedDict, total=False):
    """One row of `build/cv-activities.json` (150 rows), from
    `ingest/activities.py`. `kind` is the raw CV MACRO name; the record kind it
    becomes is `ActivityRecord.type`."""
    kind: str
    section: str
    subsection: str
    title: str
    year: str
    organization: str
    course: str
    institution: str
    award: str
    detail: str
    who: str
    when: str
    degree: str


class CvGrant(TypedDict, total=False):
    """One row of `build/cv-grants.json` (27 rows), from `ingest/grants.py`.

    The money is already INTEGER dollars here: the CV writes "$410,000." inside
    a prose argument and the ingest parses it, so no consumer has to.
    """
    macro: str
    title: str
    role: str
    sponsor: str
    sponsor_short: str
    number: str
    personnel: str
    start_year: Year
    end_year: Year
    total_usd: int
    institution_share_usd: int
    my_share_usd: int
    # Only the bare `\GrantEntry` macro, whose amount sits in the prose
    # argument rather than its own; 0 of the 27 live rows carry it.
    amount_usd: int


# `in` is a Python keyword, so the class form will not parse. Measured against
# the live file: `key`/`in`/`title` at 170/170.
ReconcileWork = TypedDict("ReconcileWork", {
    "key": NormTitle,
    "in": list[str],
    "title": str,
}, total=False)


class ReconcileNearMiss(TypedDict, total=False):
    """A pair the three-way join NOMINATES as the same work spelled two ways.
    It resolves nothing -- `ratio` is evidence for a human, never a join."""
    ratio: float
    a: ReconcileWork
    b: ReconcileWork


class ReconcileReport(TypedDict, total=False):
    """`build/reconcile.json` -- report only, no downstream consumer."""
    works: list[ReconcileWork]
    near_misses: list[ReconcileNearMiss]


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


def load_activity(path: pathlib.Path) -> ActivityRecord:
    """One talk / course / award / impact / supervision record.

    Added late: 150 of these sit on disk and `migrate/activities.py` only ever
    WROTE them, so nothing read them back and `relationship` / `type` were
    never checked against their Literals. The test suite was the first reader.
    """
    return cast("ActivityRecord", load_mapping(path))


def load_grant(path: pathlib.Path) -> Grant:
    return cast("Grant", load_mapping(path))


def load_roster_document(path: pathlib.Path) -> RosterDocument:
    """The WHOLE roster document, merge proposals included.

    `load_roster` below drops them, which is correct for a consumer that only
    needs the people and wrong for `ingest/roster.py`, which has to recover a
    reviewer's prior decisions before recomputing the proposals.
    """
    return cast("RosterDocument", load_mapping(path))


def load_roster(path: pathlib.Path) -> dict[PersonKey, Person]:
    people = load_roster_document(path).get("people")
    if not isinstance(people, dict):
        raise SystemExit(f"{path}: no `people:` mapping")
    return people


def load_venue_registry(path: pathlib.Path) -> VenueRegistry:
    """The whole venue registry, `stat_conflicts` included."""
    return cast("VenueRegistry", load_mapping(path))


def load_venues(path: pathlib.Path) -> dict[VenueKey, Venue]:
    venues = load_venue_registry(path).get("venues")
    if not isinstance(venues, dict):
        raise SystemExit(f"{path}: no `venues:` mapping")
    return venues


def load_site_reference(path: pathlib.Path) -> SiteReference:
    """A pinned `_site-reference/*.yaml`.

    One function for both files on purpose: every caller reads exactly one of
    `publications:` or `grants:` out of it, and giving each file its own loader
    would mean two names for one parse with no caller able to confuse them
    anyway.
    """
    return cast("SiteReference", load_mapping(path))


def load_records(directory: pathlib.Path) -> list[Publication]:
    """Every publication record in a directory, in key order.

    Sorted rather than glob-ordered: the CV exporter's entry numbering is
    positional, so an unordered read makes the output depend on the
    filesystem.
    """
    return [load_publication(f) for f in sorted(directory.glob("*.yaml"))]


def load_grants(directory: pathlib.Path) -> list[Grant]:
    """Every grant record in a directory, in key order.

    The grant analogue of `load_records`, and the loader
    `export/site_funding.py` has been missing: it reads grant records with
    `load_publication`, which is why two of its findings read
    `"category" is not a defined key in "Publication"`.
    """
    return [load_grant(f) for f in sorted(directory.glob("*.yaml"))]


def _load_json_rows(path: pathlib.Path) -> list[Any]:
    """A `build/*.json` artifact that must be a list of rows.

    Same argument as `load_mapping`: a truncated write parses to something
    that is not a list, and `len(doc)` on it is a plausible number rather than
    an error.
    """
    doc = json.loads(path.read_text())
    if not isinstance(doc, list):
        raise SystemExit(f"{path}: expected a JSON list, got {type(doc).__name__}")
    return cast("list[Any]", doc)


def load_cv_records(path: pathlib.Path) -> list[CvRecord]:
    return cast("list[CvRecord]", _load_json_rows(path))


def load_cv_activities(path: pathlib.Path) -> list[CvActivity]:
    return cast("list[CvActivity]", _load_json_rows(path))


def load_cv_grants(path: pathlib.Path) -> list[CvGrant]:
    return cast("list[CvGrant]", _load_json_rows(path))


def load_reconcile_report(path: pathlib.Path) -> ReconcileReport:
    """`build/reconcile.json`. No consumer reads it today -- it exists so the
    producer has a declared output shape rather than an inferred one."""
    doc = json.loads(path.read_text())
    if not isinstance(doc, dict):
        raise SystemExit(f"{path}: expected a JSON mapping, got {type(doc).__name__}")
    return cast("ReconcileReport", doc)


def load_overlay(path: pathlib.Path) -> EditorialOverlay:
    """The editorial overlay -- deliberate omissions and retirements.

    A missing file is a HARD failure at the call site rather than an empty
    default: silently publishing works someone chose to hide is the exact
    failure this file prevents.
    """
    return cast("EditorialOverlay", load_mapping(path))


def as_publication_type(value: object, where: str) -> PublicationType:
    """Narrow an untrusted string to a `PublicationType`, or fail loud.

    Lives here because C-1 puts every `cast` in this module, and because a
    runtime `in SOME_SET` test cannot narrow a type for the checker -- so each
    call site would otherwise need its own cast, which is exactly the
    per-site-judgement sprawl the convention exists to prevent.

    Raising rather than defaulting to an "other" bucket: "other" is outside
    this Literal, outside the CV exporter's SECTION_OF, and outside the
    vocabulary `tests/test_records.py` derives from that map -- so a record
    typed "other" fails the suite anyway. Failing here names the offending
    value and the file it came from; failing there names a record and leaves
    the reader to work backwards.
    """
    if value in get_args(PublicationType):
        return cast("PublicationType", value)
    raise SystemExit(
        f"{where}: {value!r} is not a publication type. Add it to "
        f"PublicationType in generator/_schema.py AND to SECTION_OF in "
        f"generator/export/cv_tex.py -- the CV exporter files an unmapped "
        f"type under reports without complaining.")


# --------------------------------------------------------------------------
# venue tiering -- produced by ingest/purdue_tiering.py, consumed by
# ingest/venue_match.py
# --------------------------------------------------------------------------
#
# These live HERE rather than in the producer because two modules share them,
# and because `_schema` is the shapes module. They are plain TypedDicts with no
# openpyxl dependency, so the consumer pays nothing at runtime for importing
# them -- which is why the TYPE_CHECKING-only import first considered for this
# is unnecessary.
#
# WHY THIS IS TYPED AT ALL, when §2 rules the private scheme docs schemaless:
# §2's row conflated two different things. There are three files under
# `venues/private/` and they ARE unrelated -- `davis-ranks.yaml` has
# ranks/overrides, `venue_aliases.yaml` has resolved/tracks/unmatched -- so the
# DOCUMENT SET is genuinely a union. But `venue_match.py --scheme` defaults to
# `purdue.yaml` specifically, which OUR OWN purdue_tiering.py writes one stage
# earlier with a declared shape. Reading our own output as `Any` is the
# omission §2 exists to prevent, not the decision it sanctions.
#
# And it is the one surface where `Any` costs something concrete: `tier` is the
# value that distinguishes FSE as Fast Software Encryption (3) from FSE as
# Foundations of Software Engineering (1). A silently-wrong tier there is off
# by two in a promotion packet, which is the documented catastrophic failure
# this pipeline is built around.

class AmbiguousAbbreviation(TypedDict):
    """One abbreviation the sheet gives more than one tier."""

    key: str
    tiers: list[int]


class VenueOverride(TypedDict, total=False):
    # Absent, not null, on the rows without an attributed override -- so the
    # emitted YAML keeps "no override" distinct from "overridden to the same
    # tier", which is the question the attribution exists to answer.
    manual_tier: int
    manual_author: str | None


class VenueTranscription(TypedDict):
    abbreviation: str | None
    full_name: str | None
    tier: int
    default_tier: int | None
    research_group: str | None
    row: int


class TieringVenue(VenueTranscription, VenueOverride):
    """One transcribed sheet row.

    Split across two bases so the override pair can be genuinely optional
    without `NotRequired[]`, while `tier` and `row` stay required -- the
    transcription loop writes both unconditionally and a reader should not
    have to guard them.
    """


class TieringScheme(TypedDict):
    """One named venue-tiering scheme, transcribed from its source document.

    NAMED rather than blessed: there is no single tier for a venue, so a
    scheme carries its own `scheme` name and `disclosure` status and an
    exporter names the one it consumes. `purdue` is private and `core2026` is
    public, which means publishing the wrong one is a confidentiality failure
    rather than a formatting one.
    """
    scheme: str
    disclosure: str
    source: str
    ambiguous_abbreviations: list[AmbiguousAbbreviation]
    venues: list[TieringVenue]


def load_tiering_scheme(path: pathlib.Path) -> TieringScheme:
    """A tiering scheme document, validated rather than asserted.

    `--scheme` is a PARAMETER, so a caller can point it at any of the three
    private documents. Declaring the return type without checking would be a
    claim about the default rather than about the file in hand, so the keys are
    verified and a mismatch fails loud -- naming the file, because "wrong
    scheme document" is otherwise indistinguishable from "scheme with no
    venues", and the second is silent.
    """
    doc = load_mapping(path)
    missing = [k for k in ("scheme", "venues") if k not in doc]
    if missing:
        raise SystemExit(
            f"{path}: not a tiering scheme document -- missing {missing}. "
            f"The scheme documents under venues/private/ are NOT "
            f"interchangeable: davis-ranks.yaml carries ranks/overrides and "
            f"venue_aliases.yaml carries resolved/tracks.")
    return cast("TieringScheme", doc)
