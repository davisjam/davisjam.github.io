"""Build the venue registry: one record per venue, acceptance stats per year.

A venue is currently a STRING repeated across publication records -- 139
copies of "Proceedings of the 48th IEEE/ACM International Conference on
Software Engineering (ICSE)" and its variants -- and the acceptance rate for
a given year is retyped on every paper published there. That is three defects
waiting to happen: a venue renamed in one record and not another, a rate
corrected on one paper and not its sibling, and no way to ask "what did I
publish at ICSE".

So the venue becomes a record and the publication points at it:

    venue: icse            year: 2026

and the long name, the short tag, and that year's acceptance statistics are
looked up. Each consumer takes what it needs -- the CV prints the full
proceedings name with the rate, the website prints "ICSE - 2026", news prints
"ICSE'26" -- from one fact rather than three.

The useful by-product is an integrity check nobody could run before. Every
paper at the same venue in the same year must quote the SAME acceptance
rate; where they disagree, at least one is wrong.
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys
from typing import TypedDict

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (   # noqa: E402  (path set above)
    CvId,
    CvRecord,
    Venue,
    VenueKey,
    VenueRegistry,
    VenueStatConflict,
    VenueYear,
    Year,
    load_cv_records,
)

# "Proceedings of the 48th IEEE/ACM International Conference on Software
# Engineering" -> the ordinal moves every year while the venue does not, so
# it is stripped for identity and the full name is kept per-year.
_ORDINAL = re.compile(r"\b(?:the\s+)?\d+(?:st|nd|rd|th)\b\s*", re.I)
_LEAD = re.compile(r"^(?:proceedings of|the proceedings of)\s+", re.I)


class _VenueDraft(TypedDict):
    """A `Venue` while `build` is still accumulating it.

    The one difference from the record is load-bearing: `names` and
    `sections` are SETS here and sorted lists in the record, because a venue
    arrives as 139 copies of one name and they must collapse before they are
    written. Naming the draft is what lets the record keep the shape it is
    actually persisted with.
    """
    key: VenueKey
    names: set[str]
    short: str | None
    sections: set[str]
    years: dict[Year, VenueYear]


class _Quoted(TypedDict):
    """Every acceptance statistic quoted for ONE venue-year, by field, plus
    the works that quoted them. More than one value in `rate` or `ratio`
    means sibling papers disagree and at least one is wrong."""
    rate: set[str]
    ratio: set[str]
    by: set[CvId]


def _new_quoted() -> _Quoted:
    return {"rate": set(), "ratio": set(), "by": set()}


def _settle(d: _VenueDraft) -> Venue:
    """Draft -> record: the sets become sorted lists and the years go
    newest-first. Field order is the draft's, so the emitted YAML does not
    move."""
    return {"key": d["key"], "names": sorted(d["names"]), "short": d["short"],
            "sections": sorted(d["sections"]),
            "years": dict(sorted(d["years"].items(), reverse=True))}


def venue_key(full: str, short: str | None) -> VenueKey:
    """Prefer the short tag the CV already assigns; fall back to the name."""
    if short:
        # "CCS'26" / "USENIX Security'26" -> "ccs" / "usenixsecurity"
        base = re.sub(r"['’]\d{2}$", "", short).strip()
        if base:
            return VenueKey(re.sub(r"[^a-z0-9]", "", base.lower()))
    name = _ORDINAL.sub("", _LEAD.sub("", full or ""))
    return VenueKey(re.sub(r"[^a-z0-9]", "", name.lower())[:48] or "unknown")


def build(records: list[CvRecord]) -> VenueRegistry:
    drafts: dict[VenueKey, _VenueDraft] = {}
    # (venue, year) -> the set of rates quoted for it. More than one means a
    # disagreement between sibling papers.
    quoted: dict[tuple[VenueKey, Year], _Quoted] = collections.defaultdict(_new_quoted)

    for r in records:
        full, short, year = r.get("venue"), r.get("venue_short"), r.get("year")
        cv_id, section = r.get("cv_id"), r.get("cv_section")
        if not full or not year or cv_id is None or section is None:
            continue
        k = venue_key(full, short)
        v = drafts.setdefault(k, {"key": k, "names": set(), "short": short,
                                  "sections": set(), "years": {}})
        v["names"].add(full)
        v["sections"].add(section)
        if short and not v["short"]:
            v["short"] = short
        y = v["years"].setdefault(year, {"full_name": full, "works": []})
        y.setdefault("works", []).append(cv_id)
        rate = r.get("acceptance_rate")
        if rate:
            y["acceptance_rate"] = rate
            quoted[(k, year)]["rate"].add(rate)
        ratio = r.get("acceptance_ratio")
        if ratio:
            y["acceptance_ratio"] = ratio
            quoted[(k, year)]["ratio"].add(ratio)
        quoted[(k, year)]["by"].add(cv_id)

    conflicts: list[VenueStatConflict] = []
    for (k, year), q in sorted(quoted.items()):
        for field in ("rate", "ratio"):
            if len(q[field]) > 1:
                conflicts.append({"venue": k, "year": year, "field": field,
                                  "values": sorted(q[field]), "works": sorted(q["by"])})

    return {"venues": {k: _settle(v) for k, v in sorted(drafts.items())},
            "stat_conflicts": conflicts}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--cv-records", type=pathlib.Path, default=pathlib.Path("build/cv-records.json"))
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    a = ap.parse_args(argv)

    data = build(load_cv_records(a.cv_records))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100))

    vs = data.get("venues", {})
    stat_conflicts = data.get("stat_conflicts", [])
    print(f"  {a.out}")
    print(f"  {len(vs)} venues from {sum(len(y.get('works', [])) for v in vs.values() for y in v.get('years', {}).values())} works")
    multi = {k: v for k, v in vs.items() if len(v.get("names", [])) > 1}
    print(f"  {len(multi)} venue(s) appear under more than one name:")
    for k, v in list(multi.items())[:6]:
        print(f"    {k}:")
        for n in v.get("names", [])[:3]:
            print(f"      {n[:72]}")
    if stat_conflicts:
        print(f"\n  ACCEPTANCE-STAT CONFLICTS ({len(stat_conflicts)}) "
              f"-- sibling papers disagree, so at least one is wrong:")
        for c in stat_conflicts[:10]:
            print(f"    {c.get('venue')} {c.get('year')} {c.get('field')}: "
                  f"{c.get('values')}  ({', '.join(c.get('works', []))})")
    else:
        print("\n  acceptance stats: no venue-year disagreements")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
