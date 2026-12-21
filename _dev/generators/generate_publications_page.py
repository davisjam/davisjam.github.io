#!/usr/bin/env python3
"""Generate the Publications page from the canonical record.

    python3 generators/generate_publications_page.py

WHY (260905). `auto-publications.md` was named "auto" but nothing generated it.
It was frozen output from the theme's old `markdown_generator/publications.json`
(119 entries) and had drifted 26 records behind `data/publications.yaml` --
missing both books, four of the seven current technical reports, and several
conference, journal and workshop papers. The site's most enumerative page was
the one page still hand-maintained, which is precisely the arrangement the
project's own rule forbids: never hand-maintain an enumerative record in page
prose.

Section order and entry shape follow the page it replaces, so this is a change
of SOURCE, not of appearance. The `us-patents` anchor is preserved because the
sidebar's "8 U.S. patents" links to it.
"""

from __future__ import annotations

import pathlib
import re
import sys

import urllib.parse

import _landmarks
import _paths
import _pubrefs
import yaml

# (heading, anchor, id-prefixes) in the order the page presents them.
SECTIONS = [
    ("Peer-reviewed conference papers, full and short", None, ("C",)),
    ("Peer-reviewed journal and magazine papers", None, ("J", "M")),
    ("Peer-reviewed workshop papers", None, ("W",)),
    ("Books", None, ("B",)),
    ("Technical reports", None, ("R",)),
    ("US patents", "us-patents", ("Pa",)),
    ("Posters", None, ("Ps",)),
]


def _label(text: str) -> str:
    """Safe for an HTML attribute: quotes and angle brackets would break it."""
    return (text.replace("&", "&amp;").replace('"', "&quot;")
                .replace("<", "&lt;").replace(">", "&gt;"))


def entry(p: dict) -> list[str]:
    """One numbered item: title, authors, venue, link -- the page's own shape."""
    out = [f"1. *{' '.join(p['title'].split())}*.  "]
    if p.get("authors"):
        # The page bolds Davis; the record stores a plain author string.
        au = " ".join(str(p["authors"]).split())
        # A LONE asterisk marks equal contribution; a PAIR is Markdown emphasis.
        # Five records carry two co-first-author markers each, so the pair bound
        # together and italicised everything between them -- W-27 rendered
        # "T.R. Schorlemmer, S" in italics. Escape singles, leave "**" alone so
        # the Davis bolding below (and the patents, which store it directly)
        # still renders.
        au = re.sub(r"(?<!\*)\*(?!\*)", r"\\*", au)
        au = au.replace("J.C. Davis", "**Davis**")
        out.append(f" {au}.  ")
    venue = p.get("venue") or ""
    year = p.get("year")
    tail = " ".join(x for x in [" ".join(str(venue).split()), str(year) if year else ""] if x)
    if tail:
        # Escape a leading "NNNN." -- a line that begins with digits and a
        # period IS an ordered-list marker in Markdown, so a record with a year
        # and no venue silently starts a new list item and pushes everything
        # after it into a phantom entry. The Software Engineering Handbook, the
        # first record here with a bare year, rendered its PDF icon as book 3.
        if re.match(r"^\d+\.", f"{tail}."):
            tail = tail + "\\"
        out.append(f" {tail}.  ")
    # An award sits after the venue and before the links: it qualifies where the
    # work appeared. W-34 carries the Grand Finals placement that W-33 used to
    # occupy as a separate entry.
    if p.get("award"):
        # A span, not the old '[Best Paper Award](){: .btn}'. That was an anchor
        # with an empty href -- a link that goes nowhere, announced to a screen
        # reader as a link. The marker is a label, so it is marked up as one.
        out.append(f' <span class="pub-award">{_label(" ".join(str(p["award"]).split()))}</span>  ')
    url = _pubrefs.paper_link(p)
    if url:
        # An anchor wrapping only an icon has no accessible name -- axe reported
        # 258 of these. The label names the specific paper rather than saying
        # "PDF" 136 times, which would be technically conformant and useless.
        label = _label(f'PDF: {" ".join(p["title"].split())}')
        out.append(f' <a href="{url}" aria-label="{label}">'
                   f'<i class="fas fa-file-pdf" aria-hidden="true"></i></a>')
    if p.get("slides"):
        # The KIND comes from the filename, because the repo's naming convention
        # already encodes it: "...-poster.pdf" against "...-slides.pptx". A
        # poster shown with a PowerPoint icon and announced as "Slides" is wrong
        # twice over, and C-7's WWW poster is the first PDF to use this field.
        name = p["slides"]
        kind, icon = (("Poster", "fa-file-image") if "poster" in name.lower()
                      else ("Slides", "fa-file-powerpoint"))
        deck = urllib.parse.quote(name)
        lab = _label(f'{kind}: {" ".join(p["title"].split())}')
        out.append(' <a href="{{ site.url }}{{ site.baseurl }}/{{ site.filesurl }}'
                   f'/publications/{deck}" aria-label="{lab}">'
                   f'<i class="fas {icon}" aria-hidden="true"></i></a>')
    # strip the trailing two-space break from whichever line ended up last
    out[-1] = out[-1].rstrip()
    if not url:
        out[-1] = out[-1].rstrip(" ")
    return out


def main() -> int:
    pubs = yaml.safe_load((_paths.DATA / "publications.yaml").read_text())["publications"]
    by_prefix: dict[str, list] = {}
    for p in pubs:
        # The id is the CV's number for the work, and OBL-RECORD-004 counts id
        # prefixes against the published CV -- so a report that is ACCEPTED to a
        # conference cannot be renumbered C-N without reading as a CV mismatch.
        # `section` declares where the page files it; the id keeps saying what
        # the CV calls it. Three ICSE'27 acceptances sat under "Technical
        # reports" with a conference venue until this existed.
        by_prefix.setdefault(p.get("section") or p["id"].split("-")[0], []).append(p)

    o = ['---', 'layout: single', 'title: "Publications"', 'permalink: /publications/',
         'author_profile: true', '---', '',
         '<!-- GENERATED by generators/generate_publications_page.py from',
         '     _dev/data/publications.yaml. Hand edits will be overwritten. -->', '',
         'Here are the publications to which I have contributed.',
         'To see them organized approximately by project, see [here](/research).', '']

    placed = 0
    excluded: set[str] = set()      # rejected by a section predicate, by design
    for heading, anchor, prefixes in SECTIONS:
        rows: list[dict] = []
        for pre in prefixes:
            for r in by_prefix.get(pre, []):
                # omit_from_page is the single declared fact for "kept in the
                # record, deliberately not shown". OBL-PUBS-001 reads the same
                # field, so the page and the check cannot disagree about it.
                if r.get("omit_from_page"):
                    excluded.add(r["id"])
                else:
                    rows.append(r)
        if not rows:
            continue
        rows.sort(key=lambda p: (-(p.get("year") or 0), p["id"]))
        head = f"## {heading}"
        if anchor:
            head = f'<h2 id="{anchor}">{heading}</h2>'
        o += ["", head, ""]
        for p in rows:
            o += entry(p)
            placed += 1

    # Students' theses live in their own record -- see data/theses.yaml for why.
    theses = yaml.safe_load((_paths.DATA / "theses.yaml").read_text())["theses"]
    if theses:
        o += ["", "## Theses", ""]
        # Doctoral before master's. A single year-sorted list interleaved them,
        # which reads as though the two are the same kind of work.
        groups = [("Doctoral", [t for t in theses if t["degree"].lower().startswith("ph")]),
                  ("Master's", [t for t in theses if not t["degree"].lower().startswith("ph")])]
        for label, rows in groups:
            if not rows:
                continue
            o += ["", f"### {label}", ""]
            for t in sorted(rows, key=lambda x: (-(x.get("year") or 0), x["author"])):
                o.append(f"1. *{' '.join(t['title'].split())}*.  ")
                o.append(f" **{t['author']}**.  ")
                # Institution comes from the record: this template hardcoded
                # "Electrical & Computer Engineering, Purdue University" for
                # every thesis, which rendered James's own Virginia Tech
                # dissertation as a Purdue ECE one.
                o.append(f" {t['degree']}, {t.get('department', '')}, "
                         f"{t.get('institution', '')} {t['year']}.  ")
                bits = []
                if t.get("pdf_url"):
                    lab = _label(f'PDF: {" ".join(t["title"].split())}')
                    bits.append(f'<a href="{t["pdf_url"]}" aria-label="{lab}">'
                                f'<i class="fas fa-file-pdf" aria-hidden="true"></i></a>')
                if t.get("slides"):
                    # quote(): several decks have spaces in their names, and a
                    # raw space in an href does not resolve.
                    slides = urllib.parse.quote(t["slides"])
                    lab = _label(f'Slides: {" ".join(t["title"].split())}')
                    bits.append('<a href="{{ site.url }}{{ site.baseurl }}/{{ site.filesurl }}'
                                f'/publications/{slides}" aria-label="{lab}">'
                                f'<i class="fas fa-file-powerpoint" aria-hidden="true"></i></a>')
                o[-1] = o[-1].rstrip() if not bits else o[-1]
                if bits:
                    o.append(" " + " ".join(bits))

    out = _paths.SITE / "auto-publications.md"
    out.write_text("\n".join(o) + "\n")
    # Two different things used to be conflated here. A record can be absent
    # because no section claims its prefix -- a real fault, and the reason this
    # returns 1 -- or because a section's predicate deliberately rejected it.
    # Reporting the second as "unknown id prefix" is a false diagnostic, and
    # returning 1 for it would fail the build on an intended exclusion.
    missing = len(pubs) - placed - len(excluded)
    note = ""
    if excluded:
        note += f"  ({len(excluded)} excluded by section filter: {', '.join(sorted(excluded))})"
    if missing:
        note += f"  ({missing} UNPLACED -- no section claims the prefix)"
    print(f"  wrote {out.name}: {placed} of {len(pubs)} records{note}")
    if missing:
        seen = {p["id"].split("-")[0] for p in pubs}
        known = {x for _, _, pre in SECTIONS for x in pre}
        print(f"  unplaced prefixes: {sorted(seen - known)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
