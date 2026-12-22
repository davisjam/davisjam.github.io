"""Emit the tenure packet's BibTeX from the records.

Same adapter shape as the website exporter, and for the same reason: the
packet generator is a large, working program that already handles DOI
lookup, author annotation, section numbering and RTF emission. Re-implementing
it would mean re-finding every bug it has fixed. So the records produce the
INPUT it already consumes, and it runs unchanged.

Its bib is currently hand-maintained and has drifted 25 entries behind --
the whole reason the packet misses recent work. Generating it closes that
gap permanently.

Two of its parsing contracts are load-bearing and easy to violate:

  booktitle/journal MUST begin with "[ACRONYM'YY] " -- `parse_venue` pulls
  the tag off the front, and `build_citation` RAISES MissingBracketTag
  without it. The acronym is then the key into the rank table.

  an arXiv entry needs its identifier, or `resolve_link` RAISES
  MissingArxivId. Records carry `eprint` now, so this is supplied rather
  than hoped for.

The rank itself is NOT emitted here. James ruled the packet consumes the
Purdue tiering spreadsheet, with his own ranks as the fallback for venues
the sheet omits; both are private, and the packet resolves them at build
time from `venues/private/`. A bib carrying ranks would be a private
artifact, which this is not.
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import load_mapping, load_publication, load_venues   # noqa: E402  (path set above)

# Record type -> BibTeX entry type, and which field holds the venue.
ENTRY = {
    "conference": ("inproceedings", "booktitle"),
    "workshop": ("inproceedings", "booktitle"),
    "poster": ("inproceedings", "booktitle"),
    "journal": ("article", "journal"),
    "magazine": ("article", "journal"),
    # The packet writes arXiv preprints as @article with a journal of
    # "[arXiv'24] arXiv preprint arXiv:2404.18801" -- not @misc.
    "report": ("article", "journal"),
    "book": ("book", None),
    "chapter": ("incollection", "booktitle"),
    "patent": ("misc", "howpublished"),
}

_ESC = {"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_", "$": r"\$"}


def bib_escape(s: object) -> str:
    out = str(s or "")
    for ch, rep in _ESC.items():
        out = out.replace(ch, rep)
    return out


def venue_tag(rec: dict, venues: dict) -> str:
    """`[ICSE'26]` -- the tag `parse_venue` requires at the front."""
    short = rec.get("venue_short")
    if not short:
        vk = rec.get("venue")
        short = (venues.get(vk) or {}).get("short") if vk else None
    yr = rec.get("year")
    if not short:
        # Fall back to the parenthetical acronym in the venue name --
        # "...Software Engineering (ICSE)" -- then to arXiv for a preprint.
        name = rec.get("venue_display") or rec.get("venue_name") or ""
        m = re.search(r"\(([A-Z][A-Za-z0-9/&.\- ]{1,18})\)\s*$", str(name))
        if m:
            short = m.group(1)
        elif rec.get("eprint") or "arxiv" in str(name).lower():
            short = "arXiv"
    if short:
        base = re.sub(r"['’]\d{2}$", "", str(short)).strip()
        return f"[{base}'{str(yr)[-2:]}]" if yr else f"[{base}]"
    return ""


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--records", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/publications/public"))
    ap.add_argument("--venues", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    ap.add_argument("--roster", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/people/public/roster.yaml"))
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("build/packet.bib"))
    a = ap.parse_args(argv)

    venues = load_venues(a.venues)
    recs = [load_publication(f) for f in sorted(a.records.glob("*.yaml"))]

    out, flags = [], []
    kinds: collections.Counter = collections.Counter()
    for rec in recs:
        kind, venue_field = ENTRY.get(rec.get("type"), ("misc", "howpublished"))
        kinds[kind] += 1
        fields: list[tuple[str, str]] = [
            ("title", bib_escape(rec.get("title"))),
            ("author", " and ".join(bib_escape(x.get("name"))
                                    for x in (rec.get("authors") or []) if x.get("name"))),
        ]
        if venue_field:
            name = rec.get("venue_display") or rec.get("venue_name") or ""
            if not name and rec.get("venue") in venues:
                yrs = venues[rec["venue"]].get("years") or {}
                name = (yrs.get(rec.get("year")) or {}).get("full_name") or ""
            tag = venue_tag(rec, venues)
            # Patents, books and chapters have no venue acronym by nature --
            # the packet formats them from publisher and number instead, so
            # flagging them was noise, not a finding.
            if not tag and rec.get("type") not in ("patent", "book", "chapter"):
                flags.append(f"{rec['key']}: no venue acronym -- the packet will "
                             f"raise MissingBracketTag")
            if rec.get("type") == "report" and rec.get("eprint"):
                name = f"arXiv preprint arXiv:{rec['eprint']}"
            if name or tag:
                fields.append((venue_field, f"{tag} {bib_escape(name)}".strip()))
        for src, dst in (("year", "year"), ("volume", "volume"), ("number", "number"),
                         ("page_range", "pages"), ("doi", "doi"), ("publisher", "publisher"),
                         ("eprint", "eprint"), ("eprint_archive", "archivePrefix")):
            if rec.get(src):
                fields.append((dst, bib_escape(rec[src])))
        if rec.get("type") == "report" and not rec.get("eprint"):
            flags.append(f"{rec['key']}: report with no arXiv id -- the packet will "
                         f"raise MissingArxivId")

        body = ",\n  ".join(f"{k} = {{{v}}}" for k, v in fields if v)
        out.append(f"@{kind}{{{rec['key']},\n  {body}\n}}")

    banner = ("% GENERATED from the scholarly-profile records by\n"
              "% generator/export/packet_bib.py. Hand edits will be overwritten.\n\n")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(banner + "\n\n".join(out) + "\n")
    print(f"  {len(out)} entries -> {a.out}")
    print(f"  by type: {dict(kinds)}")
    print(f"  {len(flags)} entry/entries would fail the packet build:")
    for f in flags[:10]:
        print(f"    {f}")
    if len(flags) > 10:
        print(f"    ... and {len(flags) - 10} more")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
