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
import pathlib
import sys
from collections.abc import Callable, Mapping, Sequence, Sized

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (CvActivity, CvGrant, CvRecord,          # noqa: E402
                     RosterDocument, VenueRegistry, load_cv_activities,
                     load_cv_grants, load_cv_records, load_mapping)

# The rows of one `build/*.json` artifact, seen through the widest shape a
# record TypedDict is assignable to. A FLOORS row names its field as a STRING,
# so the counter cannot be written against one row type; `Mapping[str, object]`
# is what lets a `list[CvRecord]` be read by a name chosen at runtime without
# the table having to widen to `Any` (docs/type-system-design.md C-7).
Rows = Sequence[Mapping[str, object]]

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

# The loader that narrows each artifact's rows, so the counts below are taken
# over the declared row type rather than over whatever `json.loads` returned.
LOADERS: dict[str, Callable[[pathlib.Path], Rows]] = {
    "build/cv-records.json": load_cv_records,
    "build/cv-activities.json": load_cv_activities,
    "build/cv-grants.json": load_cv_grants,
}

# What each file's `_schema` type declares, keyed exactly as the floor tables
# are. This is the join `unknown_floor_fields` checks: a floor names its field
# as a STRING, so a field the producer stopped writing counts zero of something
# forever and reports a clean run while doing it -- the same silent shape every
# defect in the docstring above had.
SHAPES: dict[str, frozenset[str]] = {
    "build/cv-records.json": frozenset(CvRecord.__annotations__),
    "build/cv-activities.json": frozenset(CvActivity.__annotations__),
    "build/cv-grants.json": frozenset(CvGrant.__annotations__),
    "profiles/davisjam/venues/public/registry.yaml":
        frozenset(VenueRegistry.__annotations__),
    "profiles/davisjam/people/public/roster.yaml":
        frozenset(RosterDocument.__annotations__),
}

# Floor fields that are not themselves declared fields: `len` counts the rows,
# and the rest are predicates over more than one field. Each declares the
# fields it actually reads, so the check covers those too rather than skipping
# them.
DERIVED_FIELDS: dict[str, tuple[str, ...]] = {
    "len": (),
    "supervision_subsection": ("kind", "subsection"),
}


def unknown_floor_fields() -> list[str]:
    """Floors whose field name nothing in `_schema.py` declares -- dead floors.

    This is the gate's own failure mode. A floor reads a field by a name the
    table carries as a string; rename `venue` in `ingest/cv_source.py` and
    every row answers `None`, the floor counts 0, and nothing says so.
    """
    out: list[str] = []
    for rel, what, field, _floor in FLOORS + YAML_FLOORS:
        declared = SHAPES.get(rel)
        if declared is None:
            out.append(f"{rel}: no type in _schema.py covers this file")
            continue
        for name in DERIVED_FIELDS.get(field, (field,)):
            if name not in declared:
                out.append(f"{rel}: floor {what!r} reads field {name!r}, which "
                           f"its declared shape does not have")
    return out


def count(docs: Rows, field: str) -> int:
    if field == "len":
        return len(docs)
    if field == "authors":
        total = 0
        for d in docs:
            slots = d.get("authors")
            # `Sized` rather than `list`: only the LENGTH is wanted, and
            # narrowing `object` to `list` leaves its element type unknown.
            # `str` is excluded so a field that became a string counts 0
            # rather than its character count.
            if isinstance(slots, Sized) and not isinstance(slots, str):
                total += len(slots)
        return total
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

    findings: list[str] = unknown_floor_fields()
    checked = 0
    for rel, what, field, floor in FLOORS:
        p = a.root / rel
        if not p.is_file():
            findings.append(f"MISSING  {rel} -- run the pipeline first")
            continue
        load = LOADERS.get(rel)
        if load is None:
            findings.append(f"{rel}: no loader -- a floor nothing can read")
            continue
        got = count(load(p), field)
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
