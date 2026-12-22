"""Regenerate the CV's publication lists from the records.

The CV is NOT regenerated wholesale. It is partitioned:

    GENERATED   the publication enumerate blocks -- the [C-N], [J-N], [W-N],
                [R-N], [Pa-N], [Ps-N], [B-N], [M-N] lists
    AUTHORED    everything else -- the biographical summary, the research
                statement, the teaching narrative, the preamble and macros

Only the generated blocks are rewritten, in place, byte-for-byte around the
edges. The authored prose has no record representation and must never be
touched; that is what keeps Overleaf worth editing in.

The [X-N] numbering is DERIVED here, from list position, which is what the
CV already does -- `\\begin{enumerate}[label={[C-\\arabic*]}]`. The records
carry stable slugs and say nothing about order, so the ordering rule lives
here: newest first, which is what the CV shows today.

A macro is chosen by which fields the record has, rather than being stored:
an entry with acceptance statistics gets `\\PeerReviewedConferenceEntry`, one
without gets the `NoAcceptanceStats` variant, one with an award gets the
`Award` variant. That decision used to be made by hand at each call site.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (Person, PersonKey, Publication, Venue,   # noqa: E402  (path set above)
                     VenueKey, VenueYear, load_publication, load_roster,
                     load_venues)

SECTION_RE = re.compile(r"(\\begin\{enumerate\}\[label=\{\[([A-Za-z]+)-\\arabic\*\]\}\])"
                        r"(.*?)(\\end\{enumerate\})", re.S)

# Record type -> the CV section it belongs in.
# A chapter sits in the BOOKS section -- the CV already has
# \BookChapterEntry there. Falling through to the report default put
# "Epilogue: The Computer Engineer as Tool-User" among the technical reports.
#
# Keyed by bare `str`, not `PublicationType`: the lookup is deliberately open
# -- an unrecognised type falls through to the "R" default rather than raising,
# and `tests/test_records.py` derives its closed vocabulary from this table's
# keys as a `set[str]`.
SECTION_OF: dict[str, str] = {"conference": "C", "journal": "J", "workshop": "W",
                              "report": "R", "book": "B", "chapter": "B",
                              "patent": "Pa", "poster": "Ps", "magazine": "M"}


def tex_escape(s: object) -> str:
    """Only what LaTeX actually requires in a text argument."""
    # The full set LaTeX reserves. `$` was missing on the first pass and the
    # CV failed to compile at all: an award string carrying "$50" opened math
    # mode. The extractor UNESCAPES these on the way in (\$ -> $), so the
    # exporter has to put them back, or the round-trip is lossy in a way that
    # only shows up as a fatal TeX error.
    out = str(s or "").replace("\\", r"\textbackslash{}")
    for ch in ("&", "%", "#", "_", "$", "{", "}"):
        out = out.replace(ch, "\\" + ch)
    return out.replace("~", r"\textasciitilde{}").replace("^", r"\textasciicircum{}")


def author_tex(rec: Publication, roster: dict[PersonKey, Person]) -> str:
    """`\\ul{mentee}`, `\\textbf{self}`, plain otherwise -- the CV's own marks."""
    raw = rec.get("authors_raw")
    if not (rec.get("authors") or []) and raw:
        # Better an unmarked author list than none: an entry with no authors
        # at all is worse in a CV than one missing its underlines.
        return tex_escape(str(raw).replace("**", ""))
    out: list[str] = []
    for a in rec.get("authors") or []:
        name = tex_escape(a.get("name") or "")
        pk = a.get("person")
        # `or {}` kept, not replaced by an `in` test: a roster entry that
        # parses to null is a mapping key with no mapping, and the old
        # expression tolerated it.
        person: Person = (roster.get(pk) or {}) if pk is not None else {}
        role = person.get("role")
        if "role" in a and a["role"]:
            role = a["role"]
        if role == "self":
            name = r"\textbf{" + name + "}"
        elif role == "mentee":
            name = r"\ul{" + name + "}"
        if a.get("equal_contribution"):
            name += "*"
        out.append(name)
    if len(out) <= 1:
        return "".join(out)
    if len(out) == 2:
        return f"{out[0]} and {out[1]}"
    return ", ".join(out[:-1]) + f", and {out[-1]}"


# No registry-derived fallback for the venue tag. It was tried and reverted the
# same hour: the registry knows an acronym for every venue, so deriving one puts
# a tag on entries where the author deliberately wrote a plain year, and
# `\AnnualReviewHighlight` always typesets its SECOND argument -- so a derived
# tag CHANGES the rendered CV (116 tags against the authored 81). Inventing a
# venue acronym is the same fidelity violation as inventing alt text.
#
# The real fix was upstream: carry the extracted `venue_short` onto the record
# in migrate/publications.py. Absence of the field is authored intent, and the
# `{year}{year}` form preserves it.


def year_slot(rec: Publication) -> str:
    r"""The CV's year argument: a venue tag where one is known, else the year.

    `\VenueTag{2026}{CCS}` renders "CCS'26", deriving the suffix from the year
    rather than repeating it. The literal form stated the year twice and the
    two drifted -- one entry carried EMSE'26 beside a year argument of 2027.

    Three cases, deliberately distinguishable in the output rather than
    collapsed:

      acronym known        \VenueTag[ Demo]{2019}{SIGMOD}  -> SIGMOD'19 Demo
      acronym DISPUTES     \AnnualReviewHighlight{2027}{EMSE'26}
        the year           kept literal, because which of the two is right is
                           a question about the publication
      no acronym           \AnnualReviewHighlight{2026}{2026}
                           absence is authored intent; a registry-derived tag
                           would invent 35 the author never wrote
    """
    year = rec.get("year")
    short = rec.get("venue_short")
    if not year:
        return ""
    if not short:
        return r"\AnnualReviewHighlight{" + str(year) + "}{" + str(year) + "}"
    # The migration strips a MATCHING year off the acronym; one that survives
    # here disagreed with the record and was left alone on purpose.
    if re.search(r"'\d{2}", str(short)):
        return r"\AnnualReviewHighlight{" + str(year) + "}{" + tex_escape(short) + "}"
    track = rec.get("venue_track")
    opt = "[" + tex_escape(track) + "]" if track else ""
    return r"\VenueTag" + opt + "{" + str(year) + "}{" + tex_escape(short) + "}"


def entry_tex(rec: Publication, venues: dict[VenueKey, Venue],
              roster: dict[PersonKey, Person]) -> str:
    """One `\\item \\Macro{...}` line, macro chosen by populated fields."""
    # A record may carry a TeX-specific rendering the plain title cannot
    # express -- C-13 is "ZTD" with a subscript "JAVA", which flattens to
    # "ZTD-JAVA" in plain text. Emitted verbatim: it is already LaTeX.
    title_tex = rec.get("title_tex")
    title = title_tex if title_tex else tex_escape(rec.get("title"))
    authors = author_tex(rec, roster)
    sec = SECTION_OF.get(rec.get("type", ""), "R")

    vk = rec.get("venue")
    # The CV's OWN wording. `venue_display` is the CV's; the website's lives in
    # `venue_display_site` and is read only by the site exporter.
    #
    # The two genuinely differ: the site writes "Empirical Software Engineering
    # (EMSE) (also appeared at ICSE Journal-First)" and, for a work it still
    # lists as a preprint, "arXiv" where the CV names the journal that accepted
    # it. One field held both and the site's overwrote the CV's.
    #
    # The registry was tried as the source here and is WORSE: its per-year
    # full_name is keyed by venue, and several ICSE-family venues share a key,
    # so 2027 ICSE papers came out as ICSE-SEET and USENIX Security as
    # "SECURITY".
    venue = rec.get("venue_display") or rec.get("venue_name") or ""
    if not venue and vk and vk in venues:
        yrs = venues[vk].get("years") or {}
        ryear = rec.get("year")
        vy: VenueYear = (yrs.get(ryear) or {}) if ryear is not None else {}
        venue = vy.get("full_name") or ""
    venue = tex_escape(venue)

    yr = year_slot(rec)

    if sec in ("C", "W"):
        rate = tex_escape(rec.get("acceptance_rate") or "")
        ratio = tex_escape(rec.get("acceptance_ratio") or "")
        pages = tex_escape(rec.get("pages") or "")
        award = rec.get("award")
        if award:
            return (r"\item \AwardPeerReviewedConferenceEntry{" + title + "}{" + authors +
                    "}{" + venue + "}{" + yr + "}{" + rate + "}{" + ratio + "}{" + pages +
                    "}{" + tex_escape(award) + "}")
        macro = ("PeerReviewedConferenceEntry" if rate
                 else "PeerReviewedConferenceEntryNoAcceptanceStats")
        return (r"\item " + "\\" + macro + "{" + title + "}{" + authors + "}{" + venue +
                "}{" + yr + "}{" + rate + "}{" + ratio + "}{" + pages + "}")
    if sec in ("J", "M"):
        kind = "Journal" if sec == "J" else "Magazine"
        # The macro renders "#3, #4 (#5)". #4 is the citation locator:
        # "32(20)" where a volume and an article/issue number are both known,
        # the volume alone where only it is, and the YEAR where neither is --
        # which is what the hand-written CV does today, so an entry without
        # volume data renders exactly as before.
        vol, num = rec.get("volume"), rec.get("number")
        if vol and num:
            locator = f"{tex_escape(vol)}({tex_escape(num)})"
        elif vol:
            locator = tex_escape(vol)
        else:
            locator = str(rec.get("year") or "")
        return (r"\item \PeerReviewed" + kind + "Entry{" + title + "}{" + authors +
                "}{" + venue + "}{" + locator + "}{" +
                yr + "}{" + tex_escape(rec.get("pages") or "") + "}")
    if sec == "R":
        return (r"\item \TechReportPublicationEntry{" + title + "}{" + authors +
                "}{" + venue + "}{" + yr + "}")
    if sec == "Pa":
        return (r"\item \PatentEntry{" + title + "}{" + authors + "}{" +
                tex_escape(rec.get("patent_status") or "") + "}")
    if sec == "Ps":
        poster_award = rec.get("award")
        macro = ("ShortAwardPeerReviewedPublicationEntry" if poster_award
                 else "ShortPeerReviewedPublicationEntry")
        tail = "{" + tex_escape(poster_award) + "}" if poster_award else ""
        return (r"\item " + "\\" + macro + "{" + title + "}{" + authors + "}{" + venue +
                "}{" + yr + "}" + tail)
    if rec.get("type") == "chapter":
        return (r"\item \BookChapterEntry{" + authors + "}{" + yr + "}{" + title +
                "}{" + tex_escape(rec.get("editors") or "") + "}{" +
                tex_escape(rec.get("book_title") or "") + "}{" +
                tex_escape(rec.get("edition") or "") + "}{" +
                tex_escape(rec.get("page_range") or rec.get("pages") or "") + "}{" +
                tex_escape(rec.get("publisher") or "") + "}")
    return (r"\item \BookEntry{" + authors + "}{" + yr + "}{" + title + "}{" +
            tex_escape(rec.get("pages") or "") + "}{" +
            tex_escape(rec.get("note") or "") + "}{" + tex_escape(rec.get("url") or "") + "}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("tex", type=pathlib.Path)
    ap.add_argument("--records", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/publications/public"))
    ap.add_argument("--venues", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    ap.add_argument("--roster", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/people/public/roster.yaml"))
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args(argv)

    venues = load_venues(a.venues)
    roster = load_roster(a.roster)
    recs = [load_publication(f) for f in sorted(a.records.glob("*.yaml"))]

    # Ordered as the CV orders them: newest first. The record's own CV id is
    # used only as a stable tie-break, never as the position.
    by_section: dict[str, list[Publication]] = {}
    for r in recs:
        by_section.setdefault(SECTION_OF.get(r.get("type", ""), "R"), []).append(r)
    for sec in by_section:
        # Newest first, ties broken by the STABLE record key.
        #
        # The tiebreak used to be `_cv_id` -- the positional number this
        # exporter itself reassigns on the very next line -- compared as a
        # STRING, so "C-10" sorted before "C-2". Two faults in one key: each
        # regeneration renumbered the entries, and the following regeneration
        # then sorted by the new numbers, so the CV reshuffled every cycle
        # without converging. It showed up as a 263-line diff in which
        # everything from C-4 down had moved.
        #
        # The record key is derived from author, year and title and never moves,
        # which makes the order a function of the DATA rather than of the
        # previous run's output. Regenerating twice now yields identical bytes.
        by_section[sec].sort(key=lambda r: (-(r.get("year") or 0), str(r.get("key") or "")))

    text = a.tex.read_text()
    rewritten, kept = 0, 0

    def replace(m: re.Match[str]) -> str:
        nonlocal rewritten, kept
        head, prefix, body, tail = m.group(1), m.group(2), m.group(3), m.group(4)
        if prefix not in by_section:
            kept += 1
            return m.group(0)        # grants and anything else: AUTHORED
        rewritten += 1
        items = "\n".join(entry_tex(r, venues, roster) for r in by_section[prefix])
        return f"{head}\n{items}\n{tail}"

    # Guard the page-count clause. Every conference macro prints "#N~pages."
    # unconditionally, so a record with no page count -- the three ICSE'27
    # papers, which are accepted but not yet paginated -- rendered a bare
    # "pages." Output is byte-identical where a page count exists; the clause
    # simply disappears where it does not. James sanctioned the exporter
    # owning the macros (261221).
    guarded = 0
    def guard(m: re.Match[str]) -> str:
        nonlocal guarded
        guarded += 1
        return (r"\ifx\relax" + m.group(1) + r"\relax\else " +
                m.group(1) + r"~pages.\fi")
    # The lookbehind makes this IDEMPOTENT, and it was not. The guard's own
    # output -- "\ifx\relax#7\relax\else #7~pages.\fi" -- still contains
    # "#7~pages.", so a second run wrapped it again and a third wrapped that,
    # nesting one \ifx deeper every time. It surfaced only on a round-trip
    # test, because the nesting renders identically; the exporter was quietly
    # rewriting the AUTHORED macro definitions it promises never to touch.
    text, guarded_n = re.subn(r"(?<!\\else )(#\d)~pages\.", guard, text)

    out = SECTION_RE.sub(replace, text)
    a.out.write_text(out)
    print(f"  {rewritten} publication block(s) regenerated, {kept} left authored")
    print(f"  {guarded_n} page-count clause(s) guarded against an empty value")
    print(f"  wrote {a.out}  ({len(out.splitlines())} lines, was {len(text.splitlines())})")
    for sec, rs in sorted(by_section.items()):
        print(f"    [{sec}-N] {len(rs)} entries")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
