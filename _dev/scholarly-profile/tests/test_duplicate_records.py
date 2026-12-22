"""One work, one record: a venue-year-authors collision must be accounted for.

The promotion-policy checks next door catch a REPORT shadowing its own
peer-reviewed version, matched on a shared arXiv id or an identical title.
Both signals missed the ISSTA'25 pair, which is two CV entries with the same
five authors in the same proceedings under different titles and no identifier
on either. Nothing noticed until a site export put one of them on the website
in place of the other.

So this checks the signature those two checks do not use: the same people do
not usually publish two different papers at one venue in one year. Across 146
records that signature collides exactly once, which makes it a precise test
rather than a noisy one -- it is allowed to be strict because in practice it
accuses almost nothing.

An accused group is declared in `omit-from-page.yaml`, and the declaration has
to say WHICH of the two states it is in: a pair that has been examined and is
genuinely two papers, or a question nobody has answered. The distinction is the
whole point. An allowlist with one "approved" flag would let an unresolved
duplicate sit forever looking like a decision somebody made.
"""

from __future__ import annotations

import collections

import pytest

from conftest import PROFILE
from _schema import (DuplicateDeclaration, EditorialOverlay, Publication,
                     load_overlay, load_records)

# Closed set, per `DuplicateDeclaration`. Free text here would defeat the
# reason the field exists.
RESOLUTIONS = frozenset({"distinct-works", "awaiting-ruling"})


def _records() -> list[Publication]:
    return load_records(PROFILE / "publications" / "public")


def _overlay() -> EditorialOverlay:
    return load_overlay(PROFILE / "publications" / "omit-from-page.yaml")


def _declarations() -> list[DuplicateDeclaration]:
    return _overlay().get("duplicate_declarations") or []


def _collisions() -> dict[tuple[str, str, str], list[str]]:
    """Record keys grouped by (venue, year, author list).

    Authors are compared as the full ordered list, not a first-author
    surname: a shared first author is common and would accuse unrelated work.
    """
    groups: dict[tuple[str, str, str], list[str]] = collections.defaultdict(list)
    for r in _records():
        venue, year, authors = r.get("venue"), r.get("year"), r.get("authors")
        if not (venue and year and authors):
            continue
        names = ", ".join(str(a.get("name") or a.get("person") or "")
                          for a in authors)
        groups[(str(venue), str(year), names)].append(str(r.get("key")))
    return {sig: sorted(keys) for sig, keys in groups.items() if len(keys) > 1}


def test_every_duplicate_group_is_declared() -> None:
    declared = {frozenset(str(k) for k in (d.get("keys") or []))
                for d in _declarations()}
    undeclared = [(sig[0], sig[1], keys) for sig, keys in _collisions().items()
                  if frozenset(keys) not in declared]
    assert not undeclared, (
        f"records sharing a venue, year and author list with no declaration: "
        f"{undeclared} -- the same authors publishing two papers at one venue "
        f"in one year is unusual enough to need saying so explicitly. If they "
        f"really are distinct works, declare them in omit-from-page.yaml under "
        f"`duplicate_declarations` with resolution: distinct-works. If one is a "
        f"stale retitle, retire it via `retired_cv_records`.")


def test_no_declaration_is_stale() -> None:
    """A declaration outliving its collision is worse than none: it reads as a
    resolved question while silently covering nothing, so the next real
    duplicate with those keys would pass unexamined."""
    live = {frozenset(keys) for keys in _collisions().values()}
    stale = [sorted(str(k) for k in (d.get("keys") or []))
             for d in _declarations()
             if frozenset(str(k) for k in (d.get("keys") or [])) not in live]
    assert not stale, (
        f"declared duplicate groups that no longer collide: {stale} -- the "
        f"records were split, retitled or retired. Drop the declaration.")


@pytest.mark.parametrize("decl", _declarations(),
                         ids=[",".join(str(k) for k in (d.get("keys") or []))
                              for d in _declarations()])
def test_declaration_is_well_formed(decl: DuplicateDeclaration) -> None:
    keys = [str(k) for k in (decl.get("keys") or [])]
    assert len(keys) >= 2, f"a duplicate group needs at least two keys, got {keys}"

    known = {str(r.get("key")) for r in _records()}
    assert not [k for k in keys if k not in known], (
        f"{keys}: names a record that does not exist")

    resolution = str(decl.get("resolution") or "")
    assert resolution in RESOLUTIONS, (
        f"{keys}: resolution {resolution!r} is not one of "
        f"{sorted(RESOLUTIONS)} -- the state has to be one of the two, "
        f"because 'examined and distinct' and 'nobody has decided' are not "
        f"the same claim")

    why = str(decl.get("why") or "").strip()
    assert len(why) >= 40, (
        f"{keys}: needs a stated reason, got {why!r}")


def test_unresolved_duplicates_are_reported() -> None:
    """Not a failure -- a standing reminder. An `awaiting-ruling` group is a
    question held open on purpose, and this prints it on every run so it
    cannot quietly become permanent."""
    waiting = [sorted(str(k) for k in (d.get("keys") or []))
               for d in _declarations()
               if str(d.get("resolution")) == "awaiting-ruling"]
    if waiting:
        print(f"\n  {len(waiting)} duplicate group(s) awaiting a ruling: "
              f"{waiting}")
