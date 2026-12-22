"""Write one record per grant, joining the CV and the website.

Phase 7, following the publication migration's shape: one file per grant,
facts only, with the award number as a first-class field rather than text
buried in a title.

The two sources split the work the same way publications did. The CV holds
the MONEY -- total, institution share, own share -- which nothing else
records. The website holds the project tags and the sponsor's public award
URL. Neither is a superset.

The award NUMBER is the join key where both sources have one, because it is
the only identifier a funder issues. Where the CV has none the title is the
fallback, and a grant matched on neither stays separate and is reported.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _titles import norm_title            # noqa: E402  (path set above)

STOP = {"a", "an", "the", "of", "for", "and", "in", "to", "on", "with"}


def make_key(rec: dict) -> str:
    """`nsf2026aigis` -- sponsor, start year, first content word."""
    sponsor = re.sub(r"[^a-z0-9]", "", str(rec.get("sponsor_short") or
                                           rec.get("sponsor") or "x").lower())[:12]
    year = rec.get("start_year") or "nd"
    words = re.findall(r"[A-Za-z]{3,}", str(rec.get("title") or ""))
    word = next((w.lower() for w in words if w.lower() not in STOP), "grant")
    return f"{sponsor}{year}{word}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cv-grants", type=pathlib.Path, default=pathlib.Path("build/cv-grants.json"))
    ap.add_argument("--funding", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/grants/public"))
    a = ap.parse_args(argv)

    cv = json.loads(a.cv_grants.read_text())
    site = yaml.safe_load(a.funding.read_text())["grants"]
    by_number = {str(g["number"]): g for g in site if g.get("number")}
    by_title = {norm_title(g.get("title")): g for g in site}

    records: dict[str, dict] = {}
    flags: list[str] = []
    matched_site: set[str] = set()

    for c in cv:
        rec = {k: v for k, v in c.items() if k != "macro"}
        s = (by_number.get(str(rec.get("number", "")))
             or by_title.get(norm_title(rec.get("title")))
             # "Intel: Gift of Laptops..." vs the site's "Gift of Laptops...".
             or by_title.get(norm_title(str(rec.get("title", "")).partition(":")[2])))
        if s:
            matched_site.add(s["id"])
            rec["_site_id"] = s["id"]
            for f in ("url", "projects", "sponsor", "number"):
                if s.get(f) and not rec.get(f):
                    rec[f] = s[f]
        else:
            flags.append(f"{rec.get('number') or rec.get('title','')[:40]}: no website counterpart")
        # Education-vs-research is a fact about what the grant FUNDS, and
        # the website lists them separately. Keyword-detected from the title
        # and sponsor, which is reliable here because education grants in
        # this record say so -- "Curriculum", "Engineering Education",
        # "Educational Research", "Teaching".
        # A gift-in-kind records the KIND where the sponsor belongs -- "Gift in
        # Kind (Equipment)" -- and names the actual funder in the title:
        # "Intel: Gift of Laptops...". The funder is what a sidebar should
        # credit, so it is promoted out of the title.
        if re.match(r"(?i)gift in kind", str(rec.get("sponsor", ""))):
            head, sep, tail = str(rec.get("title", "")).partition(":")
            if sep and tail.strip() and len(head) < 24:
                rec["gift_kind"] = rec["sponsor"]
                rec["sponsor"] = head.strip()
                rec["title"] = " ".join(tail.split())

        blob = f"{rec.get('title','')} {rec.get('sponsor','')}".lower()
        if any(w in blob for w in ("curricul", "engineering education",
                                   "educational", "teaching", "pedagog",
                                   "study abroad", "intercultural")):
            rec["category"] = "education"
        else:
            rec["category"] = "research"

        key = make_key(rec)
        if key in records:
            key = f"{key}-{sum(1 for k in records if k.startswith(key)) + 1}"
        rec = {"key": key, **rec}
        records[key] = rec

    extra = [s for s in site if s["id"] not in matched_site]
    for s in extra:
        rec = {"title": s.get("title"), "sponsor": s.get("sponsor"), "number": s.get("number"),
               "_site_id": s["id"], "_site_only": True}
        for f in ("url", "projects", "year", "amount"):
            if s.get(f):
                rec[f] = s[f]
        key = make_key(rec)
        if key in records:
            key = f"{key}-{sum(1 for k in records if k.startswith(key)) + 1}"
        records[key] = {"key": key, **rec}

    a.out_dir.mkdir(parents=True, exist_ok=True)
    for f in a.out_dir.glob("*.yaml"):
        f.unlink()
    for key, rec in sorted(records.items()):
        (a.out_dir / f"{key}.yaml").write_text(
            yaml.safe_dump(rec, sort_keys=False, allow_unicode=True, width=110))

    roles = collections.Counter(str(r.get("role", "?")).split(" (")[0] for r in records.values())
    total = sum(r.get("total_usd", 0) for r in records.values())
    mine = sum(r.get("my_share_usd", 0) for r in records.values())
    print(f"  {len(records)} grant records ({len(cv)} from the CV, {len(extra)} site-only)")
    print(f"  roles: {dict(roles)}")
    print(f"  ${total:,} total, ${mine:,} own share")
    print(f"  with an award number: {sum(1 for r in records.values() if r.get('number'))}")
    print(f"  with a sponsor URL:   {sum(1 for r in records.values() if r.get('url'))}")
    if flags:
        print(f"  {len(flags)} unmatched:")
        for f in flags[:6]:
            print(f"    {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
