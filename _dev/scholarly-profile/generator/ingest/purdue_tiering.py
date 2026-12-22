"""Transcribe the Purdue ECE venue-tiering spreadsheet into a scheme record.

Drop in a newer sheet, re-run, done. That is the whole contract, and it is why
this file contains NO name-matching logic: it is a faithful transcription of
what the sheet says. Matching the sheet's venue names against the names used
in publication records is a separate, hand-maintained concern
(`venue_aliases.yaml`), resolved by `resolve.py`.

The split exists because matching is where the danger is. Measured 261221
against the 2025 sheet: exact-abbreviation matching resolves only **21 of 67**
of the venues in use. The 46 misses are mostly co-located tracks the sheet does
not list separately (ASE-NIER, FSE-Artifacts, ICSE-NIER, MSR-Challenge,
DSN-Disrupt, CVPR-Findings), plus spelling variants (`ESEC/FSE` vs `FSE`,
`S&P` vs `SP`) and journals. A fuzzy matcher would quietly resolve most of
those and get some of them wrong, and a wrong tier in a promotion packet is
worse than a missing one -- so the resolver fails loud instead, and a human
decides each alias once.

OUTPUT IS PURDUE-PRIVATE. It is written under a `private/` directory, which
is git-ignored recursively and enforced by `gate/no_private_tracked.py`.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
from typing import TypedDict

import openpyxl
import yaml

SHEET = "Tiering"

# The sheet's own column order. Keyed by header text, not position, so a
# column inserted in a future edition does not silently shift the tier.
WANT = {
    "sort_order": "sort_order",
    "research_group": "research_group",
    "abbreviation": "abbreviation",
    "Full Name": "full_name",
    "default_tier": "default_tier",
    "final_tier": "final_tier",
    "manual_tier": "manual_tier",
    "manual_author": "manual_author",
}


class AmbiguousAbbreviation(TypedDict):
    """One abbreviation the sheet gives more than one tier."""

    key: str
    tiers: list[int]


class _VenueOverride(TypedDict, total=False):
    # Absent, not null, on the rows without an attributed override -- so the
    # emitted YAML keeps "no override" distinct from "overridden to the same
    # tier", which is the question the attribution exists to answer.
    manual_tier: int
    manual_author: str | None


class _VenueTranscription(TypedDict):
    abbreviation: str | None
    full_name: str | None
    tier: int
    default_tier: int | None
    research_group: str | None
    row: int


class TieringVenue(_VenueTranscription, _VenueOverride):
    """One transcribed sheet row.

    Split across two bases so the override pair can be genuinely optional
    without `NotRequired[]`, while `tier` and `row` stay required -- the
    transcription loop writes both unconditionally and a reader should not
    have to guard them.
    """


class TieringScheme(TypedDict):
    scheme: str
    disclosure: str
    source: str
    ambiguous_abbreviations: list[AmbiguousAbbreviation]
    venues: list[TieringVenue]


def _raw(row: tuple[object, ...], i: int) -> object:
    return row[i] if i < len(row) else None


def _cell_str(row: tuple[object, ...], i: int) -> str | None:
    """A text cell, whitespace-stripped, or None when the cell is empty.

    Raises on any other type rather than coercing it. openpyxl hands back a
    date, a float or a formula object for a cell that merely looks textual in
    the sheet, and str()-ing one of those is how a venue silently acquires the
    name "2025-01-01 00:00:00" -- which then resolves against nothing and
    drops the venue out of the packet without a word.
    """
    v = _raw(row, i)
    if v is None:
        return None
    if isinstance(v, str):
        return v.strip()
    raise SystemExit(
        f"sheet '{SHEET}' row has a non-text value in column index {i}: "
        f"{type(v).__name__} {v!r} -- expected text or an empty cell")


def _cell_int(row: tuple[object, ...], i: int) -> int | None:
    """A whole-number cell, or None when the cell is empty.

    Raises on anything else, including bool (Excel TRUE reads back as 1) and
    float (2.5 would truncate to 2). This is the file's one value where a
    wrong-but-plausible number is worse than a crash: it is a tier, and the
    resolver puts it straight into a promotion packet.
    """
    v = _raw(row, i)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int):
        raise SystemExit(
            f"sheet '{SHEET}' row has a non-integer value in column index {i}: "
            f"{type(v).__name__} {v!r} -- expected a whole number or an empty cell")
    return v


def _headers(header_row: tuple[object, ...]) -> dict[str, int]:
    found: dict[str, int] = {}
    for i, h in enumerate(header_row):
        if isinstance(h, str) and h.strip() in WANT:
            found[WANT[h.strip()]] = i
    missing = set(WANT.values()) - set(found)
    if missing:
        # Fail loud: a renamed column is exactly the change that would
        # otherwise produce a plausible-looking file with the wrong tiers in it.
        raise SystemExit(
            f"sheet '{SHEET}' is missing expected column(s): {sorted(missing)}\n"
            f"found headers: {list(header_row)}")
    return found


def extract(xlsx: pathlib.Path) -> TieringScheme:
    # NOT read_only: in read-only mode openpyxl streams, so ws.cell(r, c)
    # random access is O(rows) per call and 1,766 rows x 8 columns does not
    # terminate in reasonable time. Iterating rows is the supported shape.
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    if SHEET not in wb.sheetnames:
        raise SystemExit(f"{xlsx} has no sheet '{SHEET}' (has: {wb.sheetnames})")
    ws = wb[SHEET]
    rows = ws.iter_rows(values_only=True)
    col = _headers(next(rows))

    venues: list[TieringVenue] = []
    seen: dict[str, set[int]] = {}
    for r, row in enumerate(rows, start=2):
        def text(name: str) -> str | None:
            return _cell_str(row, col[name])

        def number(name: str) -> int | None:
            return _cell_int(row, col[name])

        abbr, full = text("abbreviation"), text("full_name")
        if not abbr and not full:
            continue
        final = number("final_tier")
        if final is None:
            continue
        # 143 rows in the 2025 sheet carry an attributed override. Keeping the
        # attribution is the difference between answering "why is this venue
        # tier 2" and guessing at it.
        manual = number("manual_tier")
        override: _VenueOverride = {}
        if manual is not None:
            override = {"manual_tier": manual, "manual_author": text("manual_author")}
        # Literal order is the emitted YAML's key order; `row` stays last.
        rec: TieringVenue = {
            "abbreviation": abbr,
            "full_name": full,
            "tier": final,
            "default_tier": number("default_tier"),
            "research_group": text("research_group"),
            **override,
            "row": r,
        }
        venues.append(rec)
        seen.setdefault((abbr or full or "").upper(), set()).add(rec["tier"])

    # THE ABBREVIATION IS NOT A KEY. Measured on the 2025 sheet: `FSE` is both
    # Fast Software Encryption (tier 3, Security) and Foundations of Software
    # Engineering (tier 1, PL/SE); `GI` is both Global Internet Symposium and
    # Graphics Interface. Resolving `FSE` by abbreviation would have tiered
    # every FSE paper 3 instead of 1, silently, in a promotion packet.
    #
    # Conflicts are REPORTED here, not fatal -- transcription stays faithful so
    # one typo in a 1,766-row sheet cannot block the pipeline. Strictness lives
    # in the resolver, which refuses to resolve an ambiguous key.
    conflicts: list[AmbiguousAbbreviation] = [
        {"key": k, "tiers": sorted(t)} for k, t in sorted(seen.items()) if len(t) > 1]

    return {
        "scheme": "purdue",
        "disclosure": "private",
        "source": xlsx.name,
        "ambiguous_abbreviations": conflicts,
        "venues": sorted(venues, key=lambda v: ((v["abbreviation"] or v["full_name"] or "").upper())),
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("xlsx", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/private/purdue.yaml"))
    a = ap.parse_args(argv)
    if not a.xlsx.is_file():
        raise SystemExit(f"no such file: {a.xlsx}")
    if "private" not in a.out.parts:
        # Structural, not advisory. This output is Purdue-private; writing it
        # anywhere the ignore rules do not cover is how it reaches a public repo.
        raise SystemExit(f"refusing to write Purdue tiering outside a private/ "
                         f"directory: {a.out}")

    data = extract(a.xlsx)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100))

    tiers: dict[int, int] = {}
    for v in data["venues"]:
        tiers[v["tier"]] = tiers.get(v["tier"], 0) + 1
    overrides = sum(1 for v in data["venues"] if "manual_tier" in v)
    print(f"  {a.xlsx.name} -> {a.out}")
    print(f"  {len(data['venues'])} venues   tiers " +
          "  ".join(f"{k}:{tiers[k]}" for k in sorted(tiers)) +
          f"   {overrides} attributed override(s)")
    for c in data["ambiguous_abbreviations"]:
        print(f"  AMBIGUOUS  {c['key']}: tiers {c['tiers']} -- aliases must "
              f"disambiguate by full name")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
