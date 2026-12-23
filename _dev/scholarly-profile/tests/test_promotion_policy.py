"""A report with a peer-reviewed version is REMOVED, not hidden.

User's standing custom, 261221: "If an R entry has a peer-reviewed version, my
custom is to remove it from R and list it only as peer-reviewed."

It was a hand-maintained list of one (`retired_site_ids: R-1`), which is a
record of one decision rather than a policy -- the next promotion would be
caught only if someone remembered. These checks make it mechanical.

Identity is established by the strongest available signal and never by
similarity:

    eprint id   an arXiv id is a globally unique handle on one artifact. R-1
                and W-37 both carried 2608.25174, which is what made them
                provably the same work rather than probably.
    title       exact after normalisation. Weaker -- two works CAN share a
                title -- so it is reported, not merged.

The companion half of the policy, that promotion normally drops the eprint URL
because archival proceedings carry the paper, is deliberately NOT enforced.
It is a default rather than an invariant: 70 peer-reviewed records carry an
eprint, often because the author wants the reader to reach a paywalled paper.
Enforcing it would flag the common case.
"""

from __future__ import annotations

import collections
from typing import Any

import pytest

from conftest import PROFILE, record_key_ever_existed
from _schema import (EditorialOverlay, Publication, RetiredCvRecord,
                     RetiredEntry, load_mapping, load_overlay, load_records)
from _titles import norm_title

# Sections whose presence RETIRES a report of the same work.
PEER_REVIEWED = {"conference", "journal", "workshop", "magazine", "book", "chapter"}

# Venues that publish no proceedings, where the eprint URL is the only way a
# reader reaches the paper -- so a promoted entry KEEPS it. Declared here
# rather than left implicit in a comment, because the exception is the whole
# reason W-37 looks different from every other promotion.
NON_ARCHIVAL = {"asejaws", "icsejaws"}


def _records() -> list[Publication]:
    return load_records(PROFILE / "publications" / "public")


def _overlay() -> EditorialOverlay:
    return load_overlay(PROFILE / "publications" / "omit-from-page.yaml")


def _retired() -> list[RetiredEntry]:
    return _overlay().get("retired_site_ids") or []


def test_no_report_record_duplicates_a_peer_reviewed_one() -> None:
    """The records side. A report that shares an arXiv id with a peer-reviewed
    record is the same artifact, and the report must be gone."""
    recs = _records()
    assert recs, "no publication records"
    peer_by_eprint: dict[str, list[str]] = collections.defaultdict(list)
    for r in recs:
        if r.get("type") in PEER_REVIEWED and r.get("eprint"):
            peer_by_eprint[str(r.get("eprint"))].append(str(r.get("key")))

    offenders = [
        (r.get("key"), str(r.get("eprint")), peer_by_eprint[str(r.get("eprint"))])
        for r in recs
        if r.get("type") == "report" and str(r.get("eprint") or "") in peer_by_eprint
    ]
    assert not offenders, (
        "report records superseded by a peer-reviewed version of the same "
        f"arXiv id -- remove them per the promotion policy: {offenders}")


def test_report_records_do_not_share_a_title_with_a_peer_reviewed_one() -> None:
    """Weaker signal, same policy. Two distinct works CAN share a title, so a
    hit here is a question rather than a verdict -- but an unexamined one is
    how R-1 sat beside W-37 for as long as it did."""
    recs = _records()
    peer = {norm_title(r.get("title")): str(r.get("key"))
            for r in recs if r.get("type") in PEER_REVIEWED}
    offenders = [(r.get("key"), peer[norm_title(r.get("title"))])
                 for r in recs
                 if r.get("type") == "report" and norm_title(r.get("title")) in peer]
    assert not offenders, (
        f"report and peer-reviewed records sharing a title: {offenders} -- "
        f"same work? remove the report. Different works? say so here.")


def test_every_retirement_names_a_peer_reviewed_successor() -> None:
    """A retirement claims a peer-reviewed version EXISTS. If it does not, the
    row was not promoted -- it was deleted, which is a different act and needs
    a different justification."""
    recs = _records()
    titles = {norm_title(r.get("title")) for r in recs if r.get("type") in PEER_REVIEWED}
    eprints = {str(r.get("eprint")) for r in recs
               if r.get("type") in PEER_REVIEWED and r.get("eprint")}

    ref_path = PROFILE / "_site-reference" / "publications.yaml"
    ref_rows: list[dict[str, Any]] = load_mapping(ref_path).get("publications", [])
    ref = {str(row.get("id")): row for row in ref_rows}

    unsupported: list[str] = []
    for entry in _retired():
        row = ref.get(str(entry.get("id")))
        if row is None:
            continue                      # already gone from the reference
        eprint = str(row.get("eprint") or "")
        if norm_title(row.get("title")) in titles or (eprint and eprint in eprints):
            continue
        unsupported.append(str(entry.get("id")))
    assert not unsupported, (
        f"retired with no peer-reviewed successor among the records: "
        f"{unsupported} -- that is a deletion, not a promotion")


@pytest.mark.parametrize("entry", _retired(),
                         ids=[str(e.get("id")) for e in _retired()])
def test_every_retirement_records_why(entry: RetiredEntry) -> None:
    why = str(entry.get("why") or "").strip()
    assert len(why) >= 40, (
        f"{entry.get('id')}: retirement needs a stated reason, got {why!r}")


def test_non_archival_promotions_keep_their_eprint() -> None:
    """The exception. ASE-JAWs and ICSE-JAWs publish no proceedings, so a paper
    there is reachable only via its preprint -- dropping the eprint on
    promotion would strand the reader."""
    stranded = [r.get("key") for r in _records()
                if r.get("venue") in NON_ARCHIVAL and not r.get("eprint")
                and not r.get("paper_url")]
    assert not stranded, (
        f"non-archival venue with no eprint or URL, so the paper cannot be "
        f"reached at all: {stranded}")


# ---------------------------------------------------------------------------
# The CV half of the same policy. `retired_cv_records` was added after the
# checks above and was therefore unpoliced: the site half had three checks and
# the CV half had none, which is how the first one came to retire a record
# whose successor nothing verified existed.
# ---------------------------------------------------------------------------


def _retired_cv() -> list[RetiredCvRecord]:
    return _overlay().get("retired_cv_records") or []


def test_every_cv_retirement_key_is_real() -> None:
    """A retirement must name a record that EXISTS or that once did.

    The obvious check -- the key must resolve to a live record -- was wrong
    about this mechanism, and the way it was wrong is worth keeping. A declared
    retirement is load-bearing for exactly ONE regeneration cycle: it keeps the
    work out of the CV export, the CV ships without it, and because records are
    ingested FROM the CV the record then disappears. From that point the
    retirement covers nothing, which the first version of this check reported
    as a stale key.

    "Covers nothing" is the intended end state, so it cannot be the failure.
    The failure is a key that never named anything -- a typo, which looks
    identical from the current tree and is the thing that would let a work
    quietly return. Git separates them exactly: a real key has a record file in
    history, a typo has none. The archive is used as the archive instead of
    being inferred from the live tree.
    """
    unknown = [str(e.get("key")) for e in _retired_cv()
               if not record_key_ever_existed(str(e.get("key")))]
    assert not unknown, (
        f"retired CV keys that name no record and never did: {unknown} -- a key "
        f"that never resolved retires nothing, so the work it was meant to "
        f"remove is still in the CV. Check the spelling against "
        f"profiles/*/publications/public/.")


def test_every_cv_retirement_names_a_peer_reviewed_successor() -> None:
    """Same claim as the site-side check -- a retirement asserts the work is
    listed elsewhere as peer-reviewed -- but verified against a DECLARED
    successor rather than a guessed one.

    The site half can guess, because its one retirement shared an arXiv id
    with its successor. The first CV retirement shared NEITHER a title nor an
    eprint: the report carried no eprint at all, and the accepted paper was
    retitled between submission and acceptance. Nothing in the data links the
    two, and a check that tried to infer the link would have had to match on
    author-and-year similarity -- which is how two genuinely distinct papers
    by the same group get silently merged.

    So the human who makes the call names the successor, and this verifies
    what was named: that it resolves, that it is peer-reviewed, and that it is
    not the retired record itself.
    """
    recs = _records()
    by_key = {str(r.get("key")): r for r in recs}

    problems: list[str] = []
    for entry in _retired_cv():
        key = str(entry.get("key"))
        succ = str(entry.get("successor") or "")
        if not succ:
            problems.append(f"{key}: no successor declared")
            continue
        if succ == key:
            problems.append(f"{key}: names itself as its successor")
            continue
        rec = by_key.get(succ)
        if rec is None:
            problems.append(f"{key}: successor {succ!r} matches no record")
        elif rec.get("type") not in PEER_REVIEWED:
            problems.append(
                f"{key}: successor {succ} is a {rec.get('type')!r}, not "
                f"peer-reviewed -- that is a deletion, not a promotion")
    assert not problems, "; ".join(problems)


@pytest.mark.parametrize("entry", _retired_cv(),
                         ids=[str(e.get("key")) for e in _retired_cv()])
def test_every_cv_retirement_records_why(entry: RetiredCvRecord) -> None:
    why = str(entry.get("why") or "").strip()
    assert len(why) >= 40, (
        f"{entry.get('key')}: retirement needs a stated reason, got {why!r}")
