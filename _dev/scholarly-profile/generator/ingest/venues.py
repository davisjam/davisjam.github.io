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
import json
import pathlib
import re
import sys

import yaml

# "Proceedings of the 48th IEEE/ACM International Conference on Software
# Engineering" -> the ordinal moves every year while the venue does not, so
# it is stripped for identity and the full name is kept per-year.
_ORDINAL = re.compile(r"\b(?:the\s+)?\d+(?:st|nd|rd|th)\b\s*", re.I)
_LEAD = re.compile(r"^(?:proceedings of|the proceedings of)\s+", re.I)


def venue_key(full: str, short: str | None) -> str:
    """Prefer the short tag the CV already assigns; fall back to the name."""
    if short:
        # "CCS'26" / "USENIX Security'26" -> "ccs" / "usenixsecurity"
        base = re.sub(r"['’]\d{2}$", "", short).strip()
        if base:
            return re.sub(r"[^a-z0-9]", "", base.lower())
    name = _ORDINAL.sub("", _LEAD.sub("", full or ""))
    return re.sub(r"[^a-z0-9]", "", name.lower())[:48] or "unknown"


def build(records: list[dict]) -> dict:
    venues: dict[str, dict] = {}
    # (venue, year) -> the set of rates quoted for it. More than one means a
    # disagreement between sibling papers.
    quoted: dict[tuple[str, int], dict[str, set]] = collections.defaultdict(
        lambda: {"rate": set(), "ratio": set(), "by": set()})

    for r in records:
        full, short, year = r.get("venue"), r.get("venue_short"), r.get("year")
        if not full or not year:
            continue
        k = venue_key(full, short)
        v = venues.setdefault(k, {"key": k, "names": set(), "short": short,
                                  "sections": set(), "years": {}})
        v["names"].add(full)
        v["sections"].add(r["cv_section"])
        if short and not v["short"]:
            v["short"] = short
        y = v["years"].setdefault(year, {"full_name": full, "works": []})
        y["works"].append(r["cv_id"])
        if r.get("acceptance_rate"):
            y["acceptance_rate"] = r["acceptance_rate"]
            quoted[(k, year)]["rate"].add(r["acceptance_rate"])
        if r.get("acceptance_ratio"):
            y["acceptance_ratio"] = r["acceptance_ratio"]
            quoted[(k, year)]["ratio"].add(r["acceptance_ratio"])
        quoted[(k, year)]["by"].add(r["cv_id"])

    conflicts = []
    for (k, year), q in sorted(quoted.items()):
        for field in ("rate", "ratio"):
            if len(q[field]) > 1:
                conflicts.append({"venue": k, "year": year, "field": field,
                                  "values": sorted(q[field]), "works": sorted(q["by"])})

    for v in venues.values():
        v["names"] = sorted(v["names"])
        v["sections"] = sorted(v["sections"])
        v["years"] = dict(sorted(v["years"].items(), reverse=True))
    return {"venues": dict(sorted(venues.items())), "stat_conflicts": conflicts}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--cv-records", type=pathlib.Path, default=pathlib.Path("build/cv-records.json"))
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"))
    a = ap.parse_args(argv)

    data = build(json.loads(a.cv_records.read_text()))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100))

    vs = data["venues"]
    print(f"  {a.out}")
    print(f"  {len(vs)} venues from {sum(len(y['works']) for v in vs.values() for y in v['years'].values())} works")
    multi = {k: v for k, v in vs.items() if len(v["names"]) > 1}
    print(f"  {len(multi)} venue(s) appear under more than one name:")
    for k, v in list(multi.items())[:6]:
        print(f"    {k}:")
        for n in v["names"][:3]:
            print(f"      {n[:72]}")
    if data["stat_conflicts"]:
        print(f"\n  ACCEPTANCE-STAT CONFLICTS ({len(data['stat_conflicts'])}) "
              f"-- sibling papers disagree, so at least one is wrong:")
        for c in data["stat_conflicts"][:10]:
            print(f"    {c['venue']} {c['year']} {c['field']}: {c['values']}  ({', '.join(c['works'])})")
    else:
        print("\n  acceptance stats: no venue-year disagreements")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
