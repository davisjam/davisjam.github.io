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
from _schema import load_mapping, load_venues   # noqa: E402  (path set above)

# The site's `type` vocabulary, which is not quite the records'.
TYPE_OUT = {"conference": "conference", "journal": "journal",
            "workshop": "workshop", "magazine": "magazine", "report": "report",
            "book": "book", "patent": "patent", "poster": "poster"}


def author_string(rec: dict) -> str | None:
    """`A, B, and C` -- the site's convention, from the credited names."""
    if rec.get("authors_raw"):
        return rec["authors_raw"]
    names = [a.get("name") for a in (rec.get("authors") or []) if a.get("name")]
    marked = []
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
    ref = load_mapping(a.reference)
    ref_by_id = {r["id"]: r for r in ref["publications"]}

    # Curated editorial overlay. A missing file is a HARD failure rather than a
    # default-to-empty: silently publishing works someone chose to hide is the
    # exact failure this file prevents, so it must be present or the export
    # stops.
    omit_path = a.records.parent / "omit-from-page.yaml"
    if not omit_path.is_file():
        raise SystemExit(f"missing editorial overlay {omit_path} -- refusing to "
                         f"publish, because every deliberate omission would be "
                         f"silently re-published")
    omit_doc = load_mapping(omit_path) or {}
    omit_keys = {e["key"] for e in (omit_doc.get("omit") or [])}
    # RETIRED, not hidden: a report whose peer-reviewed version exists is
    # removed from the data, because a hidden row still occupies an id and
    # still shows up in anything reading the data directly.
    retired_site_ids = {e["id"] for e in (omit_doc.get("retired_site_ids") or [])}

    out = []
    seen_ids = set()
    for f in sorted(a.records.glob("*.yaml")):
        rec = load_mapping(f)
        sid = rec.get("_site_id")
        if not sid:
            continue                       # CV-only work; not on the site yet
        seen_ids.add(sid)
        src = ref_by_id.get(sid, {})

        o: dict = {"id": sid, "type": TYPE_OUT.get(rec.get("type"), rec.get("type")),
                   "title": rec["title"]}
        au = author_string(rec)
        if au:
            o["authors"] = au
        if rec.get("year"):
            o["year"] = rec["year"]

        # The venue is rendered as the full name for the YEAR of publication,
        # because that is what the proceedings were actually called.
        # The wording this work cites, where the record has it. Falls back to
        # the registry's per-year name only when it does not.
        # The WEBSITE's wording first, then the CV's as a fallback for works
        # the site has never carried.
        if rec.get("venue_display_site") or rec.get("venue_display"):
            o["venue"] = rec.get("venue_display_site") or rec["venue_display"]
        vk = rec.get("venue")
        if not o.get("venue") and vk and vk in venues:
            years = venues[vk].get("years") or {}
            yr = rec.get("year")
            o["venue"] = ((years.get(yr) or {}).get("full_name")
                          or next(iter(venues[vk].get("names") or []), None))
        elif not o.get("venue") and rec.get("venue_name"):
            o["venue"] = rec["venue_name"]

        # Every field the record carries that the site renders. A field added
        # to the records but not listed here is silently DROPPED at the
        # cutover -- volume, number, doi and pages all were.
        for field in ("paper_url", "slides", "award", "links",
                      "volume", "number", "doi", "pages", "page_range"):
            if rec.get(field):
                o[field] = rec[field]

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

    missing = [r["id"] for r in ref["publications"] if r["id"] not in seen_ids]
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

    order = {r["id"]: i for i, r in enumerate(ref["publications"])}
    out.sort(key=lambda r: order.get(r["id"], 10_000))
    doc = {"schema_version": ref.get("schema_version", 1), "publications": out}
    if ref.get("candidates") is not None:
        doc["candidates"] = ref["candidates"]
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
