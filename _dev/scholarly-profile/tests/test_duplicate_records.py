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
to say WHICH state it is in: examined and genuinely two papers, one paper
entered twice with the surplus retired, or a question nobody has answered. The
distinction is the whole point. An allowlist with one "approved" flag would let
an unresolved duplicate sit forever looking like a decision somebody made, and
would let a decided one sit without the retirement it claims to have made.
"""

from __future__ import annotations

import collections

import pytest

from conftest import PROFILE, record_key_ever_existed
from _schema import (DuplicateDeclaration, EditorialOverlay, Publication,
                     RetiredCvRecord, load_overlay, load_records)

# Closed set, per `DuplicateDeclaration`. Free text here would defeat the
# reason the field exists.
RESOLUTIONS = frozenset({"distinct-works", "same-work", "awaiting-ruling"})


def _records() -> list[Publication]:
    return load_records(PROFILE / "publications" / "public")


def _overlay() -> EditorialOverlay:
    return load_overlay(PROFILE / "publications" / "omit-from-page.yaml")


def _declarations() -> list[DuplicateDeclaration]:
    return _overlay().get("duplicate_declarations") or []


def _retired_cv() -> list[RetiredCvRecord]:
    return _overlay().get("retired_cv_records") or []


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
    resolved question while covering nothing, so the next real duplicate with
    those keys would pass unexamined.

    But a `same-work` declaration is SUPPOSED to stop colliding. Retiring the
    surplus makes the CV ship without it, and because records are ingested from
    the CV the record file is then deleted -- so the group the declaration
    names cannot collide any more. That is the mechanism working, and the first
    version of this check would have failed one build after the ruling it was
    written to record.

    So a group whose missing members are all accounted for by a retirement is
    APPLIED, not stale. One whose members simply vanished -- split, retitled,
    deleted by hand -- still is.
    """
    live = {frozenset(keys) for keys in _collisions().values()}
    retired = {str(e.get("key")) for e in _retired_cv()}
    known = {str(r.get("key")) for r in _records()}

    stale: list[str] = []
    for decl in _declarations():
        keys = [str(k) for k in (decl.get("keys") or [])]
        if frozenset(keys) in live:
            continue                       # still colliding; the declaration works
        unexplained = [k for k in keys if k not in known and k not in retired]
        if unexplained:
            stale.append(f"{sorted(keys)} (missing and not retired: "
                         f"{sorted(unexplained)})")
    assert not stale, (
        f"declared duplicate groups that no longer collide for an unexplained "
        f"reason: {stale} -- a record was split, retitled or removed without a "
        f"retirement, so the declaration now covers nothing. Drop it, or retire "
        f"the member properly.")


@pytest.mark.parametrize("decl", _declarations(),
                         ids=[",".join(str(k) for k in (d.get("keys") or []))
                              for d in _declarations()])
def test_declaration_is_well_formed(decl: DuplicateDeclaration) -> None:
    keys = [str(k) for k in (decl.get("keys") or [])]
    assert len(keys) >= 2, f"a duplicate group needs at least two keys, got {keys}"

    # "ever existed", not "exists": a group whose surplus has been retired no
    # longer has a record file for it, which is the mechanism working rather
    # than a bad key (see `record_key_ever_existed`).
    assert not [k for k in keys if not record_key_ever_existed(k)], (
        f"{keys}: names a record that does not exist and never did")

    resolution = str(decl.get("resolution") or "")
    assert resolution in RESOLUTIONS, (
        f"{keys}: resolution {resolution!r} is not one of "
        f"{sorted(RESOLUTIONS)} -- 'examined and distinct', 'one paper, "
        f"surplus retired' and 'nobody has decided' are three different "
        f"claims and the field exists to keep them apart")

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


def test_same_work_declarations_actually_retired_the_surplus() -> None:
    """`same-work` is the one resolution that makes a checkable claim.

    It says the group is one paper entered more than once, which means exactly
    one key should still reach the CV and the rest should be retired naming
    that survivor. Declaring the verdict without performing the retirement
    would leave the CV listing the work twice under an overlay asserting the
    question was settled -- which is precisely the way an allowlist rots, so
    the claim is verified rather than trusted.
    """
    retired = {str(e.get("key")): str(e.get("successor") or "")
               for e in _retired_cv()}

    problems: list[str] = []
    for decl in _declarations():
        if str(decl.get("resolution")) != "same-work":
            continue
        keys = [str(k) for k in (decl.get("keys") or [])]
        survivors = [k for k in keys if k not in retired]
        if len(survivors) != 1:
            problems.append(
                f"{keys}: declared same-work but {len(survivors)} of them still "
                f"reach the CV ({survivors}) -- one paper should leave exactly "
                f"one entry")
            continue
        survivor = survivors[0]
        for k in keys:
            if k in retired and retired[k] != survivor:
                problems.append(
                    f"{k}: retired naming {retired[k]!r} as its successor, but "
                    f"the surviving member of its duplicate group is "
                    f"{survivor!r}")
    assert not problems, "; ".join(problems)
