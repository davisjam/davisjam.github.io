#!/usr/bin/env python3
"""Build the undergraduate-research page from data/vip.yaml.

    python3 generators/generate_vip_page.py

Teams are authored in the record; OUTCOMES are ids into publications.yaml, so a
paper's title, authors, venue and link resolve from the publication record
rather than being retyped here. An outcome naming an unknown id stops the
build, because the alternative is a card with a blank title.

CARDS, not a list: each team has a thumbnail, a roster and a paragraph, which
is more than a list item carries comfortably. The grid is CSS, so it reflows to
one column on a phone without a second markup path.
"""

from __future__ import annotations

import pathlib
import sys
import urllib.parse

import yaml

import _paths
import _pubrefs

BANNER = ("<!-- Enumerative sections on this page are GENERATED from the davis-web\n"
          "     canonical records by generators/generate_vip_page.py.\n"
          "     Edit the narrative in data/vip.yaml, or the facts in data/*.yaml.\n"
          "     Hand edits here will be overwritten. -->")


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace('"', "&quot;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def main() -> int:
    vip = yaml.safe_load((_paths.DATA / "vip.yaml").read_text())
    pubs = {p["id"]: p for p in
            yaml.safe_load((_paths.DATA / "publications.yaml").read_text())["publications"]}

    o = [f'''---
layout: single
title: "{vip["heading"]}"
permalink: /undergraduate-research/
author_profile: true
---

{BANNER}
''']
    for para in vip["intro"]:
        o.append(" ".join(str(para).split()) + "\n")

    for sem in vip["semesters"]:
        o.append(f"## {sem['term']}\n")
        # Reports live in files/vip/<term-slug>/. Derived, not configured: the
        # directory was hardcoded while one semester was the only one, and
        # would have pointed every later term at the wrong place.
        term_dir = sem["term"].lower().replace(" ", "-")

        teams = sem.get("teams") or []
        if teams:
            o.append('<div class="vip-grid" markdown="0">')
            for t in teams:
                stem = t["report"][:-4]
                pdf = urllib.parse.quote(t["report"])
                thumb = urllib.parse.quote(stem + ".png")
                roster = ", ".join(t["students"])
                star = " Authors contributed equally." if t.get("equal_contribution") else ""
                o.append(
                    '  <div class="vip-card">\n'
                    f'    <a class="vip-card__thumb" href="{{{{ site.url }}}}{{{{ site.baseurl }}}}'
                    f'/files/vip/{term_dir}/{pdf}">\n'
                    f'      <img src="{{{{ site.url }}}}{{{{ site.baseurl }}}}/files/vip/thumbs/{thumb}"\n'
                    f'           alt="First page of the report: {_esc(t["title"])}" loading="lazy">\n'
                    '    </a>\n'
                    f'    <h3 class="vip-card__title">{_esc(t["title"])}</h3>\n'
                    f'    <p class="vip-card__roster">{_esc(roster)}.{star}</p>\n'
                    f'    <p class="vip-card__deck">{_esc(" ".join(t["description"].split()))}</p>\n'
                    f'    <p class="vip-card__dl"><a href="{{{{ site.url }}}}{{{{ site.baseurl }}}}'
                    f'/files/vip/{term_dir}/{pdf}">Download the report (PDF)</a></p>\n'
                    '  </div>')
            o.append("</div>\n")

        outs = sem.get("outcomes") or []
        if outs:
            # Outcomes render as the SAME card as a team report: an earlier
            # semester shows only outcomes, and a bare paragraph beside a grid
            # of cards read as an afterthought rather than the point.
            o.append('<div class="vip-grid" markdown="0">')
            for out in outs:
                rec = pubs.get(out["ref"])
                if rec is None:
                    raise SystemExit(
                        f"vip.yaml: outcome ref {out['ref']!r} is not a publication id")
                link = _pubrefs.paper_link(rec)
                title = " ".join(rec["title"].split())
                venue = " ".join(str(rec.get("venue") or "").split())
                where = f"{venue} {rec['year']}" if venue else str(rec.get("year", ""))
                authors = rec["authors"].replace("J.C. Davis", "Davis")
                thumb = f"outcome-{out['ref']}.png"
                thumb_path = _paths.SITE / "files/vip/thumbs" / thumb
                img = ""
                if thumb_path.exists():
                    img = (f'    <a class="vip-card__thumb" href="{_esc(link)}">\n'
                           f'      <img src="{{{{ site.url }}}}{{{{ site.baseurl }}}}'
                           f'/files/vip/thumbs/{thumb}"\n'
                           f'           alt="First page of the paper: {_esc(title)}" loading="lazy">\n'
                           '    </a>\n')
                head = f'<a href="{_esc(link)}">{_esc(title)}</a>' if link else _esc(title)
                o.append(
                    '  <div class="vip-card vip-card--outcome">\n'
                    f'{img}'
                    f'    <p class="vip-card__kicker">Outcome</p>\n'
                    f'    <h3 class="vip-card__title">{head}</h3>\n'
                    f'    <p class="vip-card__roster">{_esc(authors)}.</p>\n'
                    f'    <p class="vip-card__deck">{_esc(" ".join(str(out.get("note", "")).split()))}</p>\n'
                    f'    <p class="vip-card__dl">{_esc(where)}</p>\n'
                    '  </div>')
            o.append("</div>\n")

    out_path = _paths.SITE / "_pages" / "undergraduate-research.md"
    out_path.write_text("\n".join(o) + "\n")
    teams = sum(len(s.get("teams") or []) for s in vip["semesters"])
    outs = sum(len(s.get("outcomes") or []) for s in vip["semesters"])
    print(f"  wrote {out_path.name}: {len(vip['semesters'])} semesters, "
          f"{teams} teams, {outs} outcomes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
