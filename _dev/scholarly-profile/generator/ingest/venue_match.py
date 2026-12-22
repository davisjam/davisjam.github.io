"""Match the venue names used in records against a tiering scheme's rows.

This is the one place that knows how two spellings of a venue are compared, so
the alias PROPOSER and the eventual RESOLVER cannot drift apart about it. The
proposal step was first written as a throwaway script, which quietly made the
ingest's "drop in a new sheet and re-run" promise false -- the transcription
was reproducible but the matching was not.

Matching is deliberately weak: exact, or exact-after-normalization. No edit
distance, no token overlap. On the 2025 sheet it resolves 27 of 66 venues
outright; a declared TRACK_POLICY disposes of 16 co-located tracks; 23 are
left for a human. A fuzzy matcher would
resolve most of the 41 and get an unknown number wrong, and the sheet proves
the danger is not theoretical: `FSE` is both Fast Software Encryption (tier 3)
and Foundations of Software Engineering (tier 1), so a plausible-looking match
can be off by two tiers in a promotion packet.
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys
from typing import Any, Literal, TypedDict

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (TieringScheme, TieringVenue, VenueKey,  # noqa: E402  (path set above)
                     load_mapping, load_tiering_scheme, load_venue_registry)

# A tiering scheme document -- `profiles/*/venues/private/*.yaml` -- is one of
# the four deliberately schemaless surfaces of `docs/type-system-design.md`
# §2: three unrelated documents share that filename pattern (the Purdue sheet
# transcription, the author's own ranks, and this tool's own output), so the
# document SET is a union nobody can honestly name.
#
# But `--scheme` defaults to `purdue.yaml` specifically, and THAT document is
# written one stage earlier by our own `ingest/purdue_tiering.py` with a
# declared shape. Reading our own output as `Any` is the omission §2 exists to
# prevent, not the decision it sanctions -- so the scheme is `TieringScheme`
# and `load_tiering_scheme` validates the keys rather than assuming them,
# because the three private documents are NOT interchangeable.
#
# This is the one place the distinction pays for itself: `tier` is the field
# separating FSE as Fast Software Encryption (3) from FSE as Foundations of
# Software Engineering (1), and a silently-wrong tier there is off by two in a
# promotion packet.

# Venue spellings differ in punctuation and spacing far more than in letters:
# `S&P` / `SP`, `USENIX Security` / `USENIX-Security`, `D&T` / `D & T`.
# Stripping non-alphanumerics collapses exactly that class and nothing else.
_STRIP = re.compile(r"[^A-Z0-9]")


def norm(s: object) -> str:
    return _STRIP.sub("", str(s or "").upper())


# How a co-located track relates to its parent venue's tier. Ratified by
# James 261221.
#
# NIER and Data sit one tier below the parent; Findings carries the parent's
# tier. Everything else -- posters, tools tracks, demos, mining challenges,
# work-in-progress, student research competitions -- is WORKSHOP grade:
# peer reviewed, but not carrying the parent conference's standing. An
# earlier draft gave these a separate "untiered" disposition; James collapsed
# it into workshop, which is the category his own ranks already use.
TrackDisposition = Literal["demote", "same", "workshop", "UNDECIDED"]
"""What a co-located track inherits from its parent venue. Closed, because the
whole point of this module is that an unknown track suffix stays UNDECIDED
rather than being guessed at."""

TRACK_POLICY: dict[str, TrackDisposition] = {
    "NIER": "demote",        # new ideas / emerging results: one tier lower
    "Data": "demote",
    "Findings": "same",      # same tier as the parent venue
    "Poster": "workshop",
    "Tools": "workshop",
    "Demo": "workshop",
    "Demos": "workshop",
    "Challenge": "workshop",
    "MiningChallenge": "workshop",
    "WIP": "workshop",
    "SRC": "workshop",
}

# Tracks that are their own workshop rather than a track of the parent.
TRACK_WORKSHOP = {"JAWS", "DREE", "DISRUPT", "IVR"}

# Different spellings of ONE track. MSR's mining challenge appears as both
# MSR-Challenge and MSR-MiningChallenge; they are the same venue, so they
# must resolve to the same key or a paper's venue depends on which spelling
# the record happened to use.
TRACK_ALIASES: dict[str, str] = {
    "MSR-MININGCHALLENGE": "MSR-Challenge",
    "SIGMOD-DEMOS": "SIGMOD-Demo",
    "FSE-ARTIFACTS": "FSE-Artifact",
}


class Ambiguity(TypedDict, total=False):
    """One of the rows an ambiguous abbreviation matched. Reported rather than
    resolved: `FSE` is tier 1 and tier 3 in the same sheet."""
    tier: int | None
    group: str | None
    full_name: str | None


class AliasEntry(TypedDict, total=False):
    """One venue's entry in the alias document, in any of its three sections.

    ONE shape rather than three, because the merge in `main` is a single loop
    over all three sections reading `disposition` and `sheet_full_name` off
    whatever it finds: a per-section union would make that loop need a cast
    per branch, and a cast outside `_schema.py` is banned (C-1).
    """
    # resolved / unmatched
    sheet_full_name: str | None
    group: str | None
    author_rank: str
    # resolved, ambiguous abbreviation
    AMBIGUOUS: list[Ambiguity]
    note: str
    # tracks
    track_of: str
    parent_full_name: str | None
    parent_tier: int | None
    disposition: TrackDisposition
    why: str
    same_venue_as: str
    tier: int | None


class AliasDocument(TypedDict):
    """The whole proposal document, as written to `venue_aliases.yaml`.

    Total, not `total=False`: `propose` writes all five keys unconditionally,
    and the merge loop indexes three of them.
    """
    scheme: str
    source: str | None
    resolved: dict[str, AliasEntry]
    tracks: dict[str, AliasEntry]
    unmatched_PENDING_REVIEW: dict[str, AliasEntry]


def track_disposition(suffix: str) -> tuple[TrackDisposition, str]:
    """-> (disposition, why). Unknown suffixes stay undecided, not guessed."""
    if suffix.upper() in TRACK_WORKSHOP:
        return "workshop", "its own workshop, ranked Workshop in the author's own scheme"
    for key, disp in TRACK_POLICY.items():
        if suffix.upper() == key.upper():
            return disp, {"demote": "one tier below the parent venue",
                          "same": "carries the parent venue's tier",
                          "workshop": "workshop grade: peer reviewed, does not "
                                      "carry the parent conference's standing"}[disp]
    return "UNDECIDED", "no policy for this track suffix"


def build_index(scheme: TieringScheme) -> dict[str, list[TieringVenue]]:
    """Normalized spelling -> rows. A key with rows of differing tier is
    ambiguous and must never be resolved without disambiguation.

    Rows are `TieringVenue` -- the shape purdue_tiering.py writes.
    """
    idx: dict[str, list[TieringVenue]] = collections.defaultdict(list)
    for v in scheme["venues"]:
        for field in (v.get("abbreviation"), v.get("full_name")):
            if field:
                idx[norm(field)].append(v)
    return idx


def propose(scheme: TieringScheme, venues: dict[str, str],
            full_names: dict[str, list[str]] | None = None) -> AliasDocument:
    """Propose an alias entry per venue. `venues` maps venue name -> the
    author's own rank, used only to annotate, never to decide.
    `full_names` maps the same venue name -> the full names it appears under
    in the publication records.

    Short tags alone are not enough. The Purdue sheet indexes JOURNALS by
    their ISI-style abbreviation -- `EMPIR SOFTW ENG`, `J SYST SOFTWARE`,
    `IEEE DES TEST` -- which shares no characters with `EMSE` or `JSS`. All
    three were reported as absent from a sheet that lists them, until the
    venue's FULL NAME was tried as well.
    """
    idx = build_index(scheme)
    resolved: dict[str, AliasEntry] = {}
    tracks: dict[str, AliasEntry] = {}
    unmatched: dict[str, AliasEntry] = {}

    for name in sorted(venues):
        rows = idx.get(norm(name), [])
        if not rows:
            # Try every full name this venue publishes under. The ordinal is
            # already stripped from the sheet side by build_index's keys.
            for full in (full_names or {}).get(name, []):
                stripped = re.sub(r"\b(?:the\s+)?\d+(?:st|nd|rd|th)\b\s*", "", full, flags=re.I)
                stripped = re.sub(r"^(?:proceedings of|the proceedings of)\s+", "",
                                  stripped, flags=re.I)
                rows = idx.get(norm(stripped)) or idx.get(norm(full)) or []
                if rows:
                    break
        tiers = {r["tier"] for r in rows}

        if len(tiers) == 1:
            resolved[name] = {"sheet_full_name": rows[0]["full_name"],
                              "group": rows[0]["research_group"]}
        elif len(tiers) > 1:
            # Ambiguous abbreviation. Disambiguate by research group rather
            # than by tier value -- picking "the better tier" would be
            # self-serving and would break on a venue that really is tier 3.
            groups = sorted({str(r["research_group"]) for r in rows})
            resolved[name] = {
                "sheet_full_name": None,
                "AMBIGUOUS": [{"tier": r["tier"], "group": r["research_group"],
                               "full_name": r["full_name"]} for r in rows],
                "note": f"pick one by research group: {groups}",
            }
        else:
            # A co-located track: `ASE-NIER` where `ASE` is itself listed.
            # Proposed, never assumed -- whether a satellite track inherits
            # its parent's tier is a policy question, not a lookup.
            canonical = TRACK_ALIASES.get(name.upper(), name)
            parts = re.split(r"[-/]", canonical)
            base, suffix = parts[0], (parts[1] if len(parts) > 1 else "")
            parent = idx.get(norm(base), [])
            if suffix and parent and len({r["tier"] for r in parent}) == 1:
                ptier = parent[0]["tier"]
                disp, why = track_disposition(suffix)
                entry: AliasEntry = {"track_of": base,
                                     "parent_full_name": parent[0]["full_name"],
                                     "parent_tier": ptier, "disposition": disp,
                                     "why": why}
                if canonical != name:
                    entry["same_venue_as"] = canonical
                if disp == "same":
                    entry["tier"] = ptier
                elif disp == "demote":
                    # Tier 3 is the bottom of the Purdue scale; a track of a
                    # tier-3 venue cannot be demoted further.
                    entry["tier"] = min(ptier + 1, 3)
                elif disp in ("untiered", "workshop"):
                    entry["tier"] = None
                tracks[name] = entry
            else:
                unmatched[name] = {"sheet_full_name": None, "author_rank": venues[name]}

    return {"scheme": scheme["scheme"], "source": scheme.get("source"),
            "resolved": resolved,
            "tracks": tracks,
            "unmatched_PENDING_REVIEW": unmatched}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--scheme", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/private/purdue.yaml"))
    ap.add_argument("--venues-from-config", type=pathlib.Path,
                    help="tenure-packet config.yaml, read for its `ranks` venue list")
    ap.add_argument("--registry", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/public/registry.yaml"),
                    help="venue registry, read for the full names each venue publishes under")
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/venues/private/venue_aliases.yaml"))
    a = ap.parse_args(argv)

    if "private" not in a.out.parts:
        raise SystemExit(f"refusing to write outside a private/ directory: {a.out}")
    scheme = load_tiering_scheme(a.scheme)

    if a.venues_from_config:
        # The tenure packet's own `config.yaml` -- another repo's schema, and
        # the first of the four surfaces `docs/type-system-design.md` §2
        # declares deliberately schemaless. We read `ranks` out of it and
        # nothing guarantees the rest.
        cfg: dict[str, Any] = load_mapping(a.venues_from_config)
        # The one key we do claim a shape for: rank name -> the venues ranked
        # at it. Everything else in that file stays unexamined.
        ranks: dict[str, list[str]] = cfg.get("ranks") or {}
        venues: dict[str, str] = {v: rank for rank, lst in ranks.items() for v in lst}
    else:
        raise SystemExit("--venues-from-config is required until publication "
                         "records carry structured venues (Phase 1)")

    # Preserve any human decisions already recorded, so re-running on a new
    # sheet does not discard the review it took an hour to produce.
    # Join the author's venue names to the full names the records use, via the
    # short tag the registry already keys on (`icse`, `emse`).
    full_names: dict[str, list[str]] = {}
    if a.registry.is_file():
        reg = load_venue_registry(a.registry).get("venues", {})
        by_key = {k: v.get("names", []) for k, v in reg.items()}
        for name in venues:
            k = VenueKey(re.sub(r"[^a-z0-9]", "", name.lower()))
            if k in by_key:
                full_names[name] = by_key[k]

    # This tool's OWN output, read back: a human-edited decision log whose
    # shape is whatever a reviewer wrote last, and the third of the four
    # surfaces `docs/type-system-design.md` §2 declares schemaless. Typing it
    # as `AliasDocument` would be a claim about a file we do not control.
    prior: dict[str, Any] = load_mapping(a.out) if a.out.is_file() else {}
    fresh = propose(scheme, venues, full_names)
    for section in ("resolved", "tracks", "unmatched_PENDING_REVIEW"):
        decided_before: dict[str, Any] = prior.get(section) or {}
        for name, entry in decided_before.items():
            decided = entry.get("disposition") not in (None, "UNDECIDED") or entry.get("sheet_full_name")
            if decided and name in fresh[section]:
                fresh[section][name] = entry

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(yaml.safe_dump(fresh, sort_keys=False, allow_unicode=True, width=100))
    print(f"  {a.out}")
    for section in ("resolved", "tracks", "unmatched_PENDING_REVIEW"):
        print(f"    {section:28s} {len(fresh[section])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
