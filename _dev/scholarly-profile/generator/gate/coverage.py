"""Fail when an extractor silently loses data.

Every defect in this pipeline so far has had the same shape: a change that
produced a CLEAN RUN while quietly dropping records or fields. The counts
stayed plausible, nothing raised, and the only way to notice was to look at
a number by hand. A sample from one day:

    commented-out entries parsed as live        3 retired papers resurrected
    `\\item` assumed on every macro              13 activity records of ~150
    year read only from the macro form          38 of 139 records lost a year
    grants: one macro assumed, three exist      2 grants found of 27
    venue_short took the whole macro argument   57 of 88 venue keys corrupted
    the FIX for that broke the year fallback    year coverage 129 -> 103

The last pair is why this file exists. A fix for a real bug regressed a
different field that an earlier fix had established, the record count never
moved, and the run reported success both times.

So the pipeline declares what it must produce. These are FLOORS measured
from a known-good run, not targets -- a floor that rises with the data is a
floor nobody notices falling. Raise one deliberately when real coverage
improves; never lower one to make a run pass.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import load_mapping   # noqa: E402  (path set above)

# (file, description, predicate over the loaded doc, minimum)
FLOORS: list[tuple[str, str, str, int]] = [
    ("build/cv-records.json", "publication records", "len", 139),
    ("build/cv-records.json", "author slots", "authors", 752),
    ("build/cv-records.json", "records with a year", "year", 129),
    ("build/cv-records.json", "records with a venue", "venue", 128),
    ("build/cv-records.json", "records with acceptance stats", "acceptance_rate", 74),
    ("build/cv-activities.json", "activity records", "len", 150),
    ("build/cv-activities.json", "supervision records with a subsection",
     "supervision_subsection", 30),
    ("build/cv-grants.json", "grant records", "len", 27),
    ("build/cv-grants.json", "grants with an award number", "number", 10),
    ("build/cv-grants.json", "grants with a share", "my_share_usd", 27),
]

YAML_FLOORS: list[tuple[str, str, str, int]] = [
    ("profiles/davisjam/venues/public/registry.yaml", "venues", "venues", 55),
    ("profiles/davisjam/people/public/roster.yaml", "people", "people", 290),
]


def count(docs: list[dict], field: str) -> int:
    if field == "len":
        return len(docs)
    if field == "authors":
        return sum(len(d.get("authors") or []) for d in docs)
    if field == "supervision_subsection":
        # Teaching and short-mentoring entries legitimately have no
        # subheading. Supervision entries MUST: the subsection is the only
        # thing distinguishing an advisee from a committee membership, and
        # losing it put another advisor's thesis on James's page.
        return sum(1 for d in docs
                   if d.get("kind") == "CurrentThesisSupervision" and d.get("subsection"))
    return sum(1 for d in docs if d.get(field))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path("."))
    a = ap.parse_args(argv)

    findings, checked = [], 0
    for rel, what, field, floor in FLOORS:
        p = a.root / rel
        if not p.is_file():
            findings.append(f"MISSING  {rel} -- run the pipeline first")
            continue
        got = count(json.loads(p.read_text()), field)
        checked += 1
        mark = "ok " if got >= floor else "LOW"
        print(f"  {mark}  {what:34s} {got:5d}  (floor {floor})")
        if got < floor:
            findings.append(f"{rel}: {what} fell to {got}, floor is {floor}")

    for rel, what, key, floor in YAML_FLOORS:
        p = a.root / rel
        if not p.is_file():
            findings.append(f"MISSING  {rel}")
            continue
        got = len(load_mapping(p).get(key) or {})
        checked += 1
        mark = "ok " if got >= floor else "LOW"
        print(f"  {mark}  {what:34s} {got:5d}  (floor {floor})")
        if got < floor:
            findings.append(f"{rel}: {what} fell to {got}, floor is {floor}")

    # A record count that holds while a FIELD empties is the exact shape
    # these floors exist for, so field coverage is checked per-field above
    # rather than rolled into one total.
    print()
    if findings:
        for f in findings:
            print(f"  FAIL  {f}")
        print(f"\n  {len(findings)} coverage regression(s) -- a clean run that "
              f"lost data is still a failure")
        return 1
    print(f"  PASS -- {checked} coverage floor(s) held")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
