"""Render the website's publication data FROM the records.

Deliberately an ADAPTER, not a new renderer. It emits the same
`publications.yaml` shape the existing site generator already consumes, and
that generator runs unchanged.

The reason is that Phase 4 asks one question -- do the records carry
everything the site needs? -- and re-implementing the markdown formatting
would answer a different and much noisier one. The existing renderer handles
escaping a lone equal-contribution asterisk, escaping a leading "NNNN." that
Markdown would read as a list marker, accessible labels on icon-only links,
and distinguishing a poster from a deck by filename. Rewriting all that
would mean re-finding every bug it already fixed.

So the test is clean: adapt, re-run the real generator, and diff the page.
A difference is then a MIGRATION defect, never a formatting one.

The id matters as much as the content. The site sections and sorts by id
prefix, so `_site_id` is carried through -- the records' own keys are stable
slugs and deliberately say nothing about section or order.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (Publication, SiteId, SiteRefPublication,   # noqa: E402  (path set above)
                     VenueYear, Year, load_overlay, load_publication,
                     load_site_reference, load_venues)

# The site's `type` vocabulary, which is not quite the records'.
#
# Keyed by bare `str`, not `PublicationType`: an unrecognised type falls
# through to itself rather than raising, which is what lets a new record type
# reach the site data before this table learns about it.
TYPE_OUT: dict[str, str] = {"conference": "conference", "journal": "journal",
                            "workshop": "workshop", "magazine": "magazine",
                            "report": "report", "book": "book",
                            "patent": "patent", "poster": "poster"}

# One adapted row on its way to `publications.yaml`. A MAPPING rather than a
# record shape, deliberately: the carried-reference loop below writes field
# names out of a tuple, so the key set is not knowable at author time and no
# TypedDict can describe it. `object` rather than `Any` keeps every read
# honest -- nothing here can be used as a `str` without saying `str(...)`.
SiteRow = dict[str, object]


def author_string(rec: Publication) -> str | None:
    """`A, B, and C` -- the site's convention, from the credited names."""
    raw = rec.get("authors_raw")
    if raw:
        return raw
    names = [a.get("name", "") for a in (rec.get("authors") or []) if a.get("name")]
    marked: list[str] = []
    for a in (rec.get("authors") or []):
        n = a.get("name")
        if not n:
            continue
        # A LONE asterisk is the equal-contribution marker the site stores
        # inline; the renderer escapes it. Re-emit it where the record says so.
        marked.append(n + "*" if a.get("equal_contribution") else n)
    names = marked or names
    if not names:
        return None
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def reference_id(row: SiteRefPublication) -> SiteId:
    """The site id a reference row is joined on.

    All 142 live rows carry one. A row without one cannot be matched to a
    record, carried, retired or ordered -- every use below is a join on this
    field -- so an absent id is a hard failure rather than a row that silently
    matches nothing.
    """
    if "id" not in row:
        raise SystemExit(f"reference row with no `id`: {row.get('title') or row}")
    return row["id"]


# Venue strings that mean "not yet in a venue". A record typed as one of the
# ACCEPTED_TYPES contradicts them, and the record wins.
_PREPRINT_MARKERS = ("arxiv", "preprint", "technical report", "tech report",
                     "under review", "submitted", "in submission")

ACCEPTED_TYPES = frozenset({"conference", "journal", "workshop", "magazine",
                            "book", "chapter"})


def _looks_like_a_preprint(venue: str) -> bool:
    """True when a venue string says the work has not been published yet."""
    low = str(venue or "").lower()
    return any(m in low for m in _PREPRINT_MARKERS) or low.startswith("http")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--records", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/publications/public"))
    ap.add_argument("--venues", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    ap.add_argument("--reference", type=pathlib.Path, required=True,
                    help="today's publications.yaml, for the fields not yet migrated")
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args(argv)

    venues = load_venues(a.venues)
    ref = load_site_reference(a.reference)
    if "publications" not in ref:
        raise SystemExit(f"{a.reference}: no `publications:` list -- there is "
                         f"nothing to carry the unmigrated fields from")
    ref_pubs = ref["publications"]
    ref_by_id = {reference_id(r): r for r in ref_pubs}

    # Curated editorial overlay. A missing file is a HARD failure rather than a
    # default-to-empty: silently publishing works someone chose to hide is the
    # exact failure this file prevents, so it must be present or the export
    # stops.
    omit_path = a.records.parent / "omit-from-page.yaml"
    if not omit_path.is_file():
        raise SystemExit(f"missing editorial overlay {omit_path} -- refusing to "
                         f"publish, because every deliberate omission would be "
                         f"silently re-published")
    # No `or {}` on the load: `load_overlay` goes through `load_mapping`, which
    # raises `SystemExit` for anything that is not a mapping -- an empty or
    # truncated file parses to `None` and never reaches here. The old default
    # could not fire (`docs/type-system-design.md` §7 finding 12).
    omit_doc = load_overlay(omit_path)
    omit_keys = {e["key"] for e in omit_doc.get("omit") or [] if "key" in e}
    # RETIRED, not hidden: a report whose peer-reviewed version exists is
    # removed from the data, because a hidden row still occupies an id and
    # still shows up in anything reading the data directly.
    retired_site_ids = {e["id"] for e in omit_doc.get("retired_site_ids") or []
                        if "id" in e}

    out: list[SiteRow] = []
    seen_ids: set[SiteId] = set()
    for f in sorted(a.records.glob("*.yaml")):
        rec = load_publication(f)
        sid = rec.get("_site_id")
        if not sid:
            continue                       # CV-only work; not on the site yet
        seen_ids.add(sid)
        # Widened on purpose, per C-7: the carry loop below reads field names
        # out of a tuple, which a TypedDict cannot be indexed with.
        src: dict[str, object] = dict(ref_by_id.get(sid) or {})

        o: SiteRow = {"id": sid,
                      "type": TYPE_OUT.get(rec.get("type", ""), rec.get("type")),
                      "title": rec.get("title", "")}
        au = author_string(rec)
        if au:
            o["authors"] = au
        if "year" in rec and rec["year"]:
            o["year"] = rec["year"]

        # The venue is rendered as the full name for the YEAR of publication,
        # because that is what the proceedings were actually called.
        # The wording this work cites, where the record has it. Falls back to
        # the registry's per-year name only when it does not.
        # The WEBSITE's wording first, then the CV's as a fallback for works
        # the site has never carried -- EXCEPT when the site's wording says
        # "preprint" and the record says the work has been ACCEPTED.
        #
        # `venue_display_site` comes from a PINNED reference, and a pin is a
        # snapshot: it cannot learn that a paper was accepted after it was
        # taken. Mine was pinned to a commit predating three ICSE'27
        # acceptances, so regenerating would have published "arXiv" over
        # "Empirical Software Engineering" on two journal papers and "Technical
        # report" over "Proceedings of ... ICSE-SEET" on a third. The pin had
        # been introduced to stop the website's wording overwriting the CV's,
        # and it did -- then outranked the CV on the one axis where the CV is
        # unambiguously newer.
        #
        # So: a preprint venue never survives contact with an accepted record.
        # The record's TYPE is the authority, because that is what the CV says.
        site_wording = rec.get("venue_display_site") or rec.get("venue_display")
        cv_wording = rec.get("venue_display")
        if (site_wording and cv_wording and site_wording != cv_wording
                and rec.get("type") in ACCEPTED_TYPES
                and _looks_like_a_preprint(site_wording)):
            site_wording = cv_wording
        if site_wording:
            o["venue"] = site_wording
        vk = rec.get("venue")
        venue_name = rec.get("venue_name")
        if not o.get("venue") and vk and vk in venues:
            years: dict[Year, VenueYear] = venues[vk].get("years") or {}
            yr = rec.get("year")
            vy: VenueYear = (years.get(yr) or {}) if yr is not None else {}
            o["venue"] = (vy.get("full_name")
                          or next(iter(venues[vk].get("names") or []), None))
        elif not o.get("venue") and venue_name:
            o["venue"] = venue_name

        # Every field the record carries that the site renders. A field added
        # to the records but not listed here is silently DROPPED at the
        # cutover -- volume, number, doi and pages all were.
        #
        # Read as (field, value) pairs rather than as a loop over field-name
        # strings: `rec` is a TypedDict and C-4 measures variable-key indexing
        # as the form that stops type-checking. Emission order is unchanged.
        for field, value in (("paper_url", rec.get("paper_url")),
                             ("slides", rec.get("slides")),
                             ("award", rec.get("award")),
                             ("links", rec.get("links")),
                             ("volume", rec.get("volume")),
                             ("number", rec.get("number")),
                             ("doi", rec.get("doi")),
                             ("pages", rec.get("pages")),
                             ("page_range", rec.get("page_range"))):
            if value:
                o[field] = value

        # Fields the records do not model yet. Carried from the reference so
        # the diff isolates what the MIGRATION changed, rather than drowning
        # it in everything not yet migrated.
        for field in ("patent_number", "application_number",
                      "not_yet_in_cv", "section", "projects", "role_in_project",
                      "program_notes", "program_titles", "cluster", "awards",
                      "candidates"):
            if src.get(field) is not None:
                o[field] = src[field]
        # Editorial omission, keyed by RECORD KEY rather than carried from the
        # reference by site id. Site ids are positional, so the carried form
        # attached the decision to a NUMBER: installing the generated data
        # renumbered the rows and all three omissions vanished, re-publishing
        # two works a human had chosen to hide. OBL-PUBS-001 was the only
        # thing that noticed.
        if rec.get("key") in omit_keys:
            o["omit_from_page"] = True
        out.append(o)

    missing = [sid for sid in map(reference_id, ref_pubs) if sid not in seen_ids]
    print(f"  {len(out)} records adapted; {len(missing)} site record(s) not "
          f"represented: {missing or 'none'}")
    retired = sorted(sid for sid in missing if sid in retired_site_ids)
    for sid in missing:
        if sid in retired_site_ids:
            continue
        out.append(dict(ref_by_id[sid]))
    if retired:
        print(f"  {len(retired)} site row(s) RETIRED (peer-reviewed version "
              f"supersedes them): {', '.join(retired)}")

    # Keyed by `object` rather than `SiteId`: the rows being sorted are
    # `SiteRow`s, whose `id` is an `object` because a carried reference row
    # brings its own, and widening the LOOKUP is honest where re-wrapping each
    # row's id as a `SiteId` would merely assert the join rather than check it.
    order: dict[object, int] = {reference_id(r): i for i, r in enumerate(ref_pubs)}
    out.sort(key=lambda r: order.get(r.get("id"), 10_000))
    doc: dict[str, object] = {"schema_version": ref.get("schema_version", 1),
                              "publications": out}
    candidates = ref.get("candidates")
    if candidates is not None:
        doc["candidates"] = candidates
    # Every generated artifact says so. This exporter was the only one of the
    # four without a banner -- the live file carried one because it had been
    # pasted in by hand, which is exactly the state a banner exists to prevent.
    banner = ("# GENERATED from the records in "
              "_dev/scholarly-profile/profiles/<id>/publications/\n"
              "# by generator/export/site_publications.py. Hand edits will be "
              "overwritten --\n"
              "# edit the record, or title-corrections.yaml where sources "
              "disagree.\n")
    a.out.write_text(banner + yaml.safe_dump(doc, sort_keys=False,
                                             allow_unicode=True, width=120))
    print(f"  wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
