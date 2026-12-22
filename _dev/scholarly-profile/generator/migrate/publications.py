"""Write one record per publication, joining all three sources.

This is the migration the project exists for. Each work becomes a file under
`profiles/davisjam/publications/public/<key>.yaml` holding only facts about
the work, with authors as person keys and venue as a venue key, so the CV,
the website and the promotion packet can each render it their own way from
one copy.

Where each field comes from, decided by which source actually holds it:

    authors, roles          CV      the only source that encodes them
    venue, year             CV      then the site where the CV is silent
    acceptance stats, pages CV      74 works carry them, nothing else does
    paper_url, slides       site    119 URLs and 5 decks, nowhere else
    the work itself         any     12 works exist only in the bib

The KEY is a stable slug -- `davis2027cheap` -- not a position. The CV's
[C-N] numbers are positional and renumber whenever a paper is added, which
is what made the website's ids drift; those numbers become a rendering
detail of the CV exporter.

Nothing here guesses. A work whose author cannot be resolved to a roster key,
or whose venue is unknown, is written with the raw value and FLAGGED, because
a silently dropped author is the failure this whole pipeline is built to
avoid.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import load_mapping, load_roster, load_venues   # noqa: E402  (path set above)
from _titles import norm_title            # noqa: E402  (path set above)
from _keys import compose, slug   # noqa: E402  (path set above)




def make_key(record: dict, roster: dict) -> str:
    """`davis2027cheap`: first author surname, year, first content word."""
    authors = record.get("authors") or []
    name = (authors[0].get("name") or "") if authors else ""
    surname = slug(name.split()[-1] if name.split() else "")
    return compose(surname, record.get("year"), record.get("title"))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--cv-records", type=pathlib.Path, default=pathlib.Path("build/cv-records.json"))
    ap.add_argument("--site-yaml", type=pathlib.Path, required=True)
    ap.add_argument("--roster", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/people/public/roster.yaml"))
    ap.add_argument("--venues", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    ap.add_argument("--out-dir", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/publications/public"))
    ap.add_argument("--title-aliases", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/publications/title-aliases.yaml"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "ingest"))
    import roster as roster_mod

    cv = json.loads(a.cv_records.read_text())
    site = load_mapping(a.site_yaml)["publications"]
    roster = load_roster(a.roster)
    venues = load_venues(a.venues)

    # Every spelling a roster key answers to, so an author resolves whichever
    # way the CV happened to write it.
    spelling_to_key: dict[str, str] = {}
    for k, p in roster.items():
        for s in p.get("spellings", []):
            spelling_to_key[s] = k
        if p.get("full_name"):
            spelling_to_key[p["full_name"]] = k

    venue_by_name: dict[str, str] = {}
    for k, v in venues.items():
        for n in v.get("names", []):
            venue_by_name[norm_title(n)] = k

    # Keyed on (title, section) because one WORK can legitimately appear
    # twice: "Is Reuse All You Need?" is both a technical report (R-12) and a
    # poster (Ps-3) with the same title. Title alone gave both CV records the
    # same site id, so one of them silently overwrote the other downstream.
    by_title = {(norm_title(r["title"]), r["id"].split("-")[0]): r for r in site}
    # A SECOND key into the same site table, for works that carry a globally
    # unique identifier. The CV and the website word the same patent's title
    # differently -- "Tolerance-to-Storage-Failure(s)" against "Tolerance to
    # Hardware Failures" -- so a title-only join missed it and the patent
    # became two records, which reached a published CV as two entries.
    #
    # One join with several keys, NOT a second join path: the first attempt at
    # this skipped the site record outright on a number match, which deduped
    # correctly and then dropped everything the site knew and the CV did not.
    # Pa-4 lost its venue string ("US patent, held by IBM") that way. Resolving
    # `s` here instead means the ordinary merge logic below applies unchanged.
    by_patent_site = {}
    for r in site:
        digits = re.sub(r"\D", "", str(r.get("patent_number") or ""))
        if digits:
            by_patent_site[digits] = r

    # Retitled works. A paper accepted under a new name appears in the CV
    # under the old one and on the site under the new one, and an exact join
    # then produces TWO records for ONE work -- 15 such pairs. Fuzzy matching
    # is refused everywhere else in this pipeline for good reason, so the
    # pairs are CURATED: proposed by the near-miss detector, confirmed by a
    # human, recorded here. An unconfirmed pair stays two records and is
    # reported, never silently merged.
    aliases: dict[str, str] = {}
    cv_canonical: set[str] = set()
    alias_site_id: dict[str, str] = {}
    if a.title_aliases and a.title_aliases.is_file():
        doc = load_mapping(a.title_aliases) or {}
        for entry in (doc.get("same_work") or []):
            if entry.get("confirmed"):
                aliases[norm_title(entry["cv_title"])] = norm_title(entry["site_title"])
                if entry.get("site_id"):
                    alias_site_id[norm_title(entry["cv_title"])] = entry["site_id"]
                # Which SPELLING is canonical is a separate human decision from
                # whether the two are the same work, and the merge below cannot
                # infer it: it took the site's "via Evolutionary Algorithms"
                # over the confirmed "with", the site's "A Large-Scale
                # Reproduction" over the official ACM title, and the site's
                # "Re-Identication" typo over the CV's spelling.
                if entry.get("canonical_title") == "cv":
                    cv_canonical.add(norm_title(entry["cv_title"]))

    corrections: dict[str, dict] = {}
    cpath = a.out_dir.parent / "title-corrections.yaml"
    if cpath.is_file():
        corrections = (load_mapping(cpath) or {}).get("by_site_id") or {}
    flags: list[str] = []
    records: dict[str, dict] = {}

    for c in cv:
        # The CV section says B- for both books and book CHAPTERS; the macro
        # is what distinguishes them, and it already does. Mapping on section
        # alone called a 4-page chapter in someone else's book a "book".
        kind = {"C": "conference", "J": "journal", "W": "workshop",
                "R": "report", "B": "book", "Pa": "patent",
                "Ps": "poster", "M": "magazine"}.get(c["cv_section"], "other")
        if c.get("macro") == "BookChapterEntry":
            kind = "chapter"
        rec: dict = {"type": kind, "title": c["title"]}
        key = make_key(c, roster)

        authors = []
        for au in c.get("authors") or []:
            pk = spelling_to_key.get(au["name"]) or roster_mod.key_for(au["name"])
            # The spelling used ON THIS WORK, kept alongside the key. It is
            # a fact about the publication, not about the person: the CV
            # credits "P. Amusuo" on some papers and "P.C. Amusuo" on others,
            # and a rendering cannot invent which one a given paper used.
            # Without it the exporter has keys and no names.
            entry: dict = {"person": pk, "name": au["name"]}
            if pk not in roster:
                entry["unresolved_name"] = au["name"]
                flags.append(f"{key}: author {au['name']!r} has no roster entry")
            if au.get("equal_contribution"):
                entry["equal_contribution"] = True
            authors.append(entry)
        rec["authors"] = authors

        if c.get("venue"):
            # The KEY answers "what did I publish at ICSE"; the DISPLAY string
            # is how this particular work cites its venue, and the two sources
            # word it differently -- the CV writes "Proceedings of the 48th
            # International Conference on Software Engineering", the site
            # writes the same with "IEEE/ACM" and a "(ICSE)" suffix. Matching
            # those by similarity is the fuzzy-matching this pipeline refuses
            # everywhere else, so the wording is stored rather than inferred.
            # Same decision as author names, for the same reason.
            # Some TechReportPublicationEntry rows put the arXiv URL in the
            # venue slot. A URL is a link, not a venue, and rendering it as
            # one printed "https://arxiv.org/pdf/..." where the venue goes.
            if not re.match(r"https?://", c["venue"].strip()):
                rec["venue_display"] = c["venue"]
            vk = venue_by_name.get(norm_title(c["venue"]))
            if vk:
                rec["venue"] = vk
            else:
                rec["venue_name"] = c["venue"]
                flags.append(f"{key}: venue not in the registry: {c['venue'][:48]!r}")
        # `venue_short` belongs here and was missing, which cost 71 venue tags
        # in a CV that reached Overleaf. The exporter reads it to fill the
        # venue-tag macro's acronym argument; absent from the record, it fell
        # back to repeating the year.
        #
        # It is carried rather than DERIVED from the venue registry on purpose.
        # Deriving it looks equivalent and is not: the registry knows an acronym
        # for every venue, so a derived tag appears on entries where the author
        # deliberately wrote none -- 116 tags against the 81 in the authored CV.
        # Inventing 35 is the same fidelity violation as inventing alt text. The
        # authored value is the fact; the registry is the fallback for records
        # with no CV counterpart, where there is nothing to preserve.
        for f in ("year", "acceptance_rate", "acceptance_ratio", "pages", "award",
                  "volume", "number", "doi", "patent_status", "publisher",
                  "editors", "book_title", "venue_short"):
            if c.get(f):
                rec[f] = c[f]

        ct = norm_title(c["title"])
        cross_section = False
        s = by_title.get((ct, c["cv_section"]))
        if s is None:
            # Section-blind fallback. The section is in the key to separate two
            # works that share a title across sections, but that is also
            # exactly what happens when a PREPRINT IS ACCEPTED: "Software
            # Engineering in the Age of Delegation" is R-16 (report) on the
            # website and C-1 (conference) in the CV the day ICSE-SEET accepts
            # it. Keying on the section meant the two stopped matching, the
            # record lost its `_site_id`, and the exporter dropped it from the
            # website -- which is how three ICSE'27 papers vanished from the
            # publications page.
            #
            # Only when the title is UNIQUE across sections, so the
            # disambiguation the section provides is never given up.
            same = [r for r in site if norm_title(r["title"]) == ct]
            if len(same) == 1:
                s = same[0]
                cross_section = True
        if s is None and c.get("patent_status"):
            # Title join missed; try the patent number, which identifies the
            # work regardless of how either source words its title.
            pm = re.search(r"\b([\d,]{7,}(?:\s*[A-Z]\d?)?)\b", c["patent_status"])
            if pm:
                s = by_patent_site.get(re.sub(r"\D", "", pm.group(1)))
        if s is None and ct in aliases:
            # Prefer the row the alias NAMES. Three site rows share the title
            # "Model-Based Agentic Software Engineering" -- the book under its
            # former name, its tech report, and the ASE-JAWs workshop paper --
            # so "first row with this title" picked whichever came first.
            want_id = alias_site_id.get(ct)
            s = (next((r for r in site if r["id"] == want_id), None) if want_id
                 else None)
            if s is None:
                s = next((r for r in site if norm_title(r["title"]) == aliases[ct]), None)
            if s is not None:
                # The site sometimes folds the VENUE into the title --
                # "Machine Learning Supply Chain Security. 2023 Purdue CERIAS
                # Symposium (CERIAS'23)". The CV keeps them separate, which
                # is the right shape, so the SHORTER title wins.
                # Two different cases, and length cannot tell them apart.
                # If the site title merely APPENDS the venue to the CV's,
                # the CV's is the clean one. Otherwise the site carries the
                # confirmed canonical title. Deciding on length picked the
                # stale "AI Safety in the Eyes of..." over the published
                # "AI failures in the eyes of...", which is 3 characters
                # longer.
                # Third revision of this rule, and the reason it needed one:
                # "the site title merely appends to the CV's" is TRUE both when
                # the appendage is a venue and when it is the rest of the real
                # title. Keeping the CV's on a prefix match dropped "and
                # Bypassing Modern Defenses" from the SecDev poster (Ps-1).
                #
                # So judge the APPENDAGE, not the lengths. In this data a
                # folded-in venue always carries a year or a URL -- "2024 Purdue
                # CERIAS Symposium (CERIAS'24)", "https://arxiv.org/... 2025" --
                # and title words never do. Anything else is title content, and
                # the fuller title wins.
                st, ct_ = norm_title(s["title"]), norm_title(rec["title"])
                if ct_ in cv_canonical:
                    pass                      # the CV spelling was ruled canonical
                elif not st.startswith(ct_):
                    rec["title"] = s["title"]
                elif st != ct_:
                    tail = s["title"][len(rec["title"]):]
                    venue_ish = bool(re.search(r"\d{4}|https?://", tail))
                    if not venue_ish:
                        rec["title"] = s["title"]
        if s:
            # Each surface keeps its own wording. The site writes
            # "...Software Engineering (ICSE)" and the CV writes
            # "...Software Engineering"; the site's goes in venue_display for
            # the site exporter, the CV's stays in the venue registry's
            # per-year full_name for the CV exporter. Neither is normalized
            # into the other, because the difference is editorial, not an
            # error to be reconciled.
            # ...EXCEPT across sections. A cross-section match means the work
            # has MOVED -- a preprint that ICSE-SEET accepted is R-16 (report)
            # on the website and C-1 (conference) in the CV -- and there the
            # CV is the authority on where it was published. Taking the site's
            # wording put "Technical report" back on an accepted conference
            # paper, which the render gate caught as a 968-line diff.
            # The site's wording goes in its OWN field. Writing it over
            # `venue_display` meant the CV rendered the website's phrasing --
            # "arXiv" in place of the journal that accepted the paper, and the
            # site's "(also appeared at ICSE Journal-First)" parenthetical.
            # Each surface keeps its own wording, which is what the comment
            # above always claimed and one shared field could not deliver.
            if s.get("venue"):
                rec["venue_display_site"] = s["venue"]
                rec.setdefault("venue_display", s["venue"])
            # The CV LAGS the site -- that is the premise of this project, not
            # an edge case. Three reports became ICSE'27 papers on the website
            # before the CV caught up, and preferring the CV unconditionally
            # demoted them back to technical reports. So where the two
            # disagree, the source with the LATER year wins; it is the one
            # that has seen the acceptance.
            if s.get("year") and (not c.get("year") or s["year"] > c["year"]):
                rec["year"] = s["year"]
                if s.get("venue"):
                    vk = venue_by_name.get(norm_title(s["venue"]))
                    rec.pop("venue_name", None)
                    if vk:
                        rec["venue"] = vk
                    else:
                        rec.pop("venue", None)
                        rec["venue_name"] = s["venue"]
                if s.get("venue"):
                    rec["venue_display"] = s["venue"]
                if s.get("type"):
                    rec["type"] = s["type"]
                rec["_newer_on_site"] = True
            for f in ("paper_url", "slides"):
                if s.get(f):
                    rec[f] = s[f]
            # Fill fields the CV simply does not carry, whichever source is
            # newer. This used to sit inside the newer-than-the-CV branch, so
            # correcting J-1/J-2/J-9's years -- which made the site no longer
            # newer -- silently stopped their article numbers coming through.
            for f in ("award", "year", "patent_number", "volume", "number", "doi", "page_range"):
                if s.get(f) and not rec.get(f):
                    rec[f] = s[f]
            # The site records facts the CV has not absorbed yet -- W-34's
            # Grand Finals placement was added to the website today and the
            # CV does not carry it. Take the site's value only where the CV
            # has NONE, so a richer CV value is never overwritten by a
            # shorter site one.

            if s.get("links"):
                rec["links"] = s["links"]
            rec["_site_id"] = s["id"]
        rec["_cv_id"] = c["cv_id"]

        # A reader wants to know whether this is a 2-page or a 50-page
        # document, not which pages it occupied. Publishers give a RANGE, so
        # the count is derived from it when it is not recorded directly --
        # 532--537 is 6 pages, inclusive of both ends.
        if rec.get("page_range") and not rec.get("pages"):
            m = re.match(r"\s*(\d+)\s*(?:--|–|-)\s*(\d+)\s*$", str(rec["page_range"]))
            if m:
                lo, hi = int(m.group(1)), int(m.group(2))
                if hi >= lo:
                    rec["pages"] = str(hi - lo + 1)
                    rec["pages_derived_from_range"] = True

        # Canonical rulings override BOTH sources. Where the CV and the site
        # disagree on a title, a type or an award, the answer is stated once
        # in title-corrections.yaml and both exporters follow it -- which is
        # what makes this a single source of truth rather than a third copy.
        # The arXiv identifier, parsed from the URL rather than left for each
        # consumer to re-derive. The packet RAISES MissingArxivId without it.
        for u in (rec.get("paper_url"), (rec.get("links") or {}).get("paper")):
            m = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", str(u or ""))
            if m:
                rec["eprint"] = m.group(1)
                rec["eprint_archive"] = "arXiv"
                break

        # The patent number and grant date, which live as prose in
        # patent_status -- "IBM, U.S. patent 11,176,090 B2. Granted Nov. 16,
        # 2021". The packet needs a display form AND a digits-only form.
        if rec.get("patent_status"):
            ps = rec["patent_status"]
            m = re.search(r"\b([\d,]{7,}(?:\s*[A-Z]\d?)?)\b", ps)
            if m:
                rec["patent_number"] = m.group(1).strip()
                rec["patent_number_digits"] = re.sub(r"\D", "", m.group(1))
            m = re.search(r"Granted\s+([A-Z][a-z]{2})\w*\.?\s+(\d{1,2}),\s*(\d{4})", ps)
            if m:
                # ISO, not "2021-Nov-16": the packet parses this with a date
                # formatter, and a month NAME is not a date.
                months = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
                          "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
                mo = months.get(m.group(1))
                if mo:
                    rec["patent_granted"] = f"{m.group(3)}-{mo:02d}-{int(m.group(2)):02d}"
                # A granted patent IS dated, so it should never be undated.
                # The CV's patent entries carry no separate year field -- the
                # year only exists inside the prose status string -- so a
                # patent whose website counterpart failed to join arrived with
                # no year at all and keyed as `davisnd...`.
                rec.setdefault("year", int(m.group(3)))

        if rec.get("_site_id") in corrections:
            rec.update(corrections[rec["_site_id"]])

        # AFTER corrections, deliberately. A ruling can REPLACE the tag --
        # J-1's EMSE'26 became bare EMSE once the real bib arrived -- and
        # splitting first meant the pre-correction value was judged, so a
        # resolved disagreement still reported itself as unresolved.
        # Split "CCS'26" into the acronym and the year it asserts, so the CV
        # states the year ONCE -- in the year argument -- and the tag derives
        # its suffix. The duplication was not hypothetical: one entry carried
        # EMSE'26 beside a year argument of 2027, and nothing reconciled them.
        #
        # Where the embedded year DISAGREES with the record's year, the literal
        # is kept and flagged rather than silently rewritten: which of the two
        # is right is a question about the publication, not about parsing.
        if rec.get("venue_short"):
            vm = re.match(r"^(.*?)'(\d{2})(.*)$", rec["venue_short"])
            if vm and rec.get("year"):
                asserted, actual = vm.group(2), str(rec["year"])[2:]
                if asserted == actual:
                    rec["venue_short"] = vm.group(1)
                    if vm.group(3):
                        # The track follows the YEAR -- "VLDB'20--Industry
                        # track" -- so it cannot just be glued onto the acronym.
                        rec["venue_track"] = vm.group(3)
                else:
                    flags.append(
                        f"{key}: venue tag {rec['venue_short']!r} asserts year "
                        f"'{asserted} but the record says {rec['year']} -- tag "
                        f"left literal, resolve by hand")


        if key in records:
            key = f"{key}-{sum(1 for k in records if k.startswith(key)) + 1}"
        records[key] = rec

    # Site records with no CV counterpart -- preprints and the three ICSE'27
    # papers the CV has not caught up with.
    cv_titles = {(norm_title(c["title"]), c["cv_section"]) for c in cv}

    # Backstop for the patent join above. The CV-loop lookup handles the case
    # where the CV names the patent number in its status prose; this catches the
    # reverse -- a site patent whose CV counterpart records no number at all --
    # so neither direction can mint a duplicate. Deliberately NOT a fuzzy title
    # match: no threshold separates "same patent worded differently" from "two
    # patents sharing a lead phrase", and a number does.
    by_patent = {r["patent_number_digits"]: k for k, r in records.items()
                 if r.get("patent_number_digits")}
    built_titles = {norm_title(r.get("title")) for r in records.values()}
    claimed_site_ids = {r["_site_id"] for r in records.values() if r.get("_site_id")}
    extra = 0
    for s in site:
        digits = re.sub(r"\D", "", str(s.get("patent_number") or ""))
        if digits and digits in by_patent and s["id"] not in claimed_site_ids:
            records[by_patent[digits]].setdefault("_site_id", s["id"])
            continue
        if s["id"] in claimed_site_ids:
            continue
        # Section-blind duplicate guard, the counterpart of the section-blind
        # JOIN above. `cv_titles` is keyed by (title, section), so a work that
        # MOVED sections -- a preprint the CV now lists as a conference paper --
        # failed this filter and became a second record. Seven did, each one a
        # duplicate of a work already in the CV under a variant title, and they
        # grew the regenerated CV by seven entries and a page.
        if norm_title(s["title"]) in built_titles:
            continue
        if (norm_title(s["title"]), s["id"].split("-")[0]) in cv_titles \
                or norm_title(s["title"]) in set(aliases.values()) \
                or s.get("omit_from_page"):
            continue
        # Resolve the site's author STRING into slots, the same as the CV's.
        # Leaving it as raw text meant these 20 records rendered with no
        # authors at all in the CV -- the three ICSE'27 papers appeared with
        # a title and nothing else.
        slots = []
        for nm in re.split(r",\s*(?:and\s+)?|\s+and\s+", str(s.get("authors") or "")):
            nm = nm.replace("**", "").strip().rstrip("*")
            if not nm:
                continue
            pk = spelling_to_key.get(nm) or roster_mod.key_for(nm)
            slot = {"person": pk, "name": nm}
            if pk not in roster:
                flags.append(f"{s['id']}: author {nm!r} has no roster entry")
            slots.append(slot)
        rec = {"type": s.get("type", "other"), "title": s["title"],
               "authors": slots, "_site_id": s["id"]}
        if not slots and s.get("authors"):
            rec["authors_raw"] = s["authors"]
        for f in ("year", "paper_url", "slides", "award", "patent_number", "links"):
            if s.get(f):
                rec[f] = s[f]
        # `venue` is a KEY everywhere else in this schema; the site stores a
        # display STRING there. Writing it straight through produced records
        # whose venue looked present and resolved to nothing, so the exporter
        # silently dropped it -- the three ICSE'27 papers rendered with a bare
        # year and no venue at all.
        if s.get("venue"):
            rec["venue_display"] = s["venue"]
        # Key off the RESOLVED authors. Passing an empty list here produced
        # keys like "anon2026identity" -- the slots were built a few lines
        # above and then ignored.
        skey = make_key(rec, roster)
        if skey in records:
            skey = f"{skey}-{sum(1 for k in records if k.startswith(skey)) + 1}"
        records[skey] = rec
        extra += 1

    # Derivations that apply to EVERY record. These used to live inside the
    # CV loop, so a site-only record with an arXiv URL got no identifier --
    # and the packet RAISES without one.
    for rec in records.values():
        if not rec.get("eprint"):
            for u in (rec.get("paper_url"), (rec.get("links") or {}).get("paper")):
                m = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", str(u or ""))
                if m:
                    rec["eprint"] = m.group(1)
                    rec["eprint_archive"] = "arXiv"
                    break

    print(f"  {len(records)} records ({len(cv)} from the CV, {extra} site-only)")
    print(f"  {len(flags)} flag(s)")
    for f in flags[:12]:
        print(f"    {f}")
    if len(flags) > 12:
        print(f"    ... and {len(flags) - 12} more")

    if a.dry_run:
        print("\n  dry run -- nothing written")
        return 0
    a.out_dir.mkdir(parents=True, exist_ok=True)
    # Clear before writing, the same way the activities migration does. Writing
    # WITHOUT clearing makes this directory append-only: a record that stops
    # being produced -- because a join was fixed, a source entry was removed, or
    # a key changed -- lingers forever and still feeds every exporter
    # downstream.
    #
    # That is how one patent became two in the CV pushed to Overleaf. Fixing
    # the join merged the records correctly, and the orphan from the previous
    # run stayed on disk, so the duplicate survived a fix that had actually
    # worked. Every count in the run reported the orphan as a real record.
    stale = {f.stem for f in a.out_dir.glob("*.yaml")} - set(records)
    for f in a.out_dir.glob("*.yaml"):
        f.unlink()
    for key, rec in sorted(records.items()):
        # schema/publication.md declares a `key:`; records only had it as the
        # filename stem, so every consumer had to re-derive it from the path.
        rec = {"key": key, **rec}
        (a.out_dir / f"{key}.yaml").write_text(
            yaml.safe_dump(rec, sort_keys=False, allow_unicode=True, width=100))
    print(f"\n  wrote {len(records)} file(s) to {a.out_dir}")
    # Named, not just counted: a record disappearing is either a fix landing or
    # data being lost, and only a human reading the keys can tell which.
    if stale:
        print(f"  removed {len(stale)} record(s) no longer produced: "
              f"{', '.join(sorted(stale))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
