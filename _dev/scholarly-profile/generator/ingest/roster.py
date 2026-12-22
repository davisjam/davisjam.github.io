"""Build the person roster: one identity per human, many spellings.

Author roles are the reason the whole schema exists -- the CV underlines
mentees, the website bolds only Davis, the promotion packet wants superscript
G/U -- and all three need to agree on WHO each author is. That cannot be done
on name strings: the CV alone spells the same person `K. Davis` and
`K.A. Davis`, while `J.C. Davis` and `W. Davis` are different people with the
same surname.

So each author slot points at a person key, and this builds the key set.

Two sources, spelled differently on purpose:
  CV `.tex`            initials form   `P.C. Amusuo`
  tenure config.yaml   full names      `Paschal C. Amusuo`
joined on surname plus initials.

NOTHING IS MERGED AUTOMATICALLY when it is uncertain. A near-match --
`K. Davis` against `K.A. Davis` -- is PROPOSED for review, never collapsed.
Silently merging two people would attribute one person's papers to another in
a promotion packet; silently splitting one person costs a line in a review
list. The costs are not symmetric.

Mentee status comes from the CV, where it is already public (underlined in a
published PDF). The graduate/undergraduate split lives only in the private
overlay: it is the packet's concern, and it is personnel detail the CV does
not disclose.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
import unicodedata

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (PersonKey, SupervisionRelationship,   # noqa: E402
                     load_mapping)

_SUFFIX = {"jr", "sr", "ii", "iii", "iv"}


def split_name(name: str) -> tuple[list[str], str]:
    """-> (initials, surname). Handles `P.C. Amusuo` and `Paschal C. Amusuo`."""
    parts = [p for p in re.split(r"\s+", name.strip()) if p]
    while parts and parts[-1].lower().strip(".") in _SUFFIX:
        parts.pop()
    if not parts:
        return [], ""
    surname = parts[-1]
    initials: list[str] = []
    for p in parts[:-1]:
        # `P.C.` is two initials in one token; `Paschal` is one.
        initials += [c.upper() for c in re.findall(r"[A-Za-z]", p)] if "." in p \
            else [p[0].upper()]
    return initials, surname


def key_for(name: str) -> PersonKey:
    """The ONE producer of a `PersonKey`. Wrapped here so no caller has to.

    Both migrations import this rather than re-deriving a key, which is the
    only reason the author slots and the roster can be joined at all.
    """
    initials, surname = split_name(name)
    flat = unicodedata.normalize("NFKD", surname).encode("ascii", "ignore").decode()
    return PersonKey(
        (re.sub(r"[^a-z]", "", flat.lower()) + "-" + "".join(initials).lower()) or "unknown")


# The CV's supervision section has four subheadings, and the difference
# between them is NOT cosmetic: committee CHAIR means James advised the
# student, committee MEMBER means he served on their committee. Conflating
# them put another advisor's PhD thesis on James's publications page on
# 261221. The distinction is derived here rather than left to a reader.
SUPERVISION_ROLE: dict[str, SupervisionRelationship] = {
    "Chair": "advisee", "Member": "committee"}


def supervision_relationship(subsection: str) -> SupervisionRelationship | None:
    for token, rel in SUPERVISION_ROLE.items():
        if token.lower() in (subsection or "").lower():
            return rel
    return None


def build(cv_records: list[dict], cfg: dict, activities: list[dict] | None = None,
          decisions: dict | None = None, site_authors: list[str] | None = None) -> dict:
    # Every spelling seen, with where it was seen -- so a reviewer deciding a
    # proposed merge can look at the actual papers rather than guess.
    seen: dict[str, dict] = {}
    for r in cv_records:
        for a in r.get("authors") or []:
            e = seen.setdefault(a["name"], {"spelling": a["name"], "roles": set(), "works": []})
            if a.get("role"):
                e["roles"].add(a["role"])
            e["works"].append(r["cv_id"])

    people: dict[str, dict] = {}
    for spelling, info in seen.items():
        k = key_for(spelling)
        p = people.setdefault(k, {"key": k, "spellings": [], "role": None, "works": []})
        p["spellings"].append(spelling)
        p["works"] += info["works"]
        for role in info["roles"]:
            # self wins over mentee: Davis is never his own mentee.
            if role == "self" or p["role"] is None:
                p["role"] = role

    # Authors who appear ONLY on the website. The roster was built from the
    # CV and the tenure config, so a co-author on a paper the CV has not
    # caught up with had no entry at all -- three on the ICSE-SEET paper.
    for nm in (site_authors or []):
        k = key_for(nm)
        if k not in people:
            people[k] = {"key": k, "spellings": [nm], "role": None, "works": [],
                         "note": "from the website; not yet in the CV"}

    # Full names from the tenure roster, joined on the same key.
    # `group` is G or U -- graduate or undergraduate. It was bound and never
    # used, so the distinction was read and discarded on every run. The
    # promotion packet marks mentee authors with a G or U superscript and
    # cannot derive it from anything else: `role: mentee` means "underlined
    # in the CV" and carries no degree level, and `relationship` distinguishes
    # committee chair from member. 72 names carry it; without this the packet
    # could mark only 55 of 107 mentees.
    for group, names in (cfg.get("students") or {}).items():
        for full in names:
            k = key_for(full)
            if group in ("G", "U"):
                people.setdefault(k, {"key": k, "spellings": [], "role": "mentee",
                                      "works": []})["degree_level"] = group
            if k in people:
                people[k].setdefault("full_name", full)
            else:
                people[k] = {"key": k, "spellings": [], "role": "mentee",
                             "full_name": full, "works": [],
                             "note": "in the student roster, no CV authorship found"}
    for full in cfg.get("advisors") or []:
        # The tenure config stores advisors "Surname, First".
        norm = " ".join(reversed([x.strip() for x in full.split(",")])) if "," in full else full
        people.setdefault(key_for(norm), {"key": key_for(norm), "spellings": [],
                                          "role": "advisor", "full_name": norm, "works": []})

    # Proposed merges: same surname, one initial set a prefix of the other.
    # `K. Davis` / `K.A. Davis` lands here. `J.C. Davis` / `W. Davis` does not.
    by_surname: dict[str, list[str]] = collections.defaultdict(list)
    for k in people:
        by_surname[k.rsplit("-", 1)[0]].append(k)
    merges = []
    for surname, keys in by_surname.items():
        for i, a in enumerate(sorted(keys)):
            for b in sorted(keys)[i + 1:]:
                ia, ib = a.rsplit("-", 1)[1], b.rsplit("-", 1)[1]
                if ia and ib and (ia.startswith(ib) or ib.startswith(ia)):
                    merges.append({"keys": [a, b],
                                   "spellings": sorted(set(people[a]["spellings"]
                                                           + people[b]["spellings"])),
                                   "works": {a: people[a]["works"][:4], b: people[b]["works"][:4]},
                                   "same_person": None})

    # Supervision relationships, from the CV subheading each entry sits under.
    for a in (activities or []):
        if a.get("kind") != "CurrentThesisSupervision":
            continue
        rel = supervision_relationship(a.get("subsection", ""))
        if not rel:
            continue
        who = re.sub(r"\(.*?\)", "", a.get("who", ""))
        who = re.split(r",", who)[0].replace("Dr. ", "").strip()
        if not who:
            continue
        k = key_for(who)
        p = people.setdefault(k, {"key": k, "spellings": [], "role": None,
                                  "full_name": who, "works": []})
        p["relationship"] = rel
        p["supervision"] = {"degree": a.get("degree"), "when": a.get("when"),
                            "subsection": a.get("subsection")}

    # Prior decisions, keyed by the pair. Restored BEFORE the apply step:
    # build() recomputes proposals from scratch every run, so a confirmation
    # restored afterwards would arrive too late to merge anything.
    for m in merges:
        d = (decisions or {}).get(tuple(sorted(m["keys"])))
        if d is not None:
            m.update(d)

    # The decisive test. If two keys appear as SEPARATE authors on the SAME
    # paper, they are two people -- nobody is listed twice in one author
    # list. If they never co-occur, that is consistent with one person whose
    # name is spelled two ways. This settles cases that name similarity and
    # paper counts cannot.
    key_authors: dict[str, set[str]] = collections.defaultdict(set)
    for r in cv_records:
        for au in r.get("authors") or []:
            key_authors[r["cv_id"]].add(key_for(au["name"]))
    for m in merges:
        a, b = m["keys"]
        together = sorted(w for w, ks in key_authors.items() if a in ks and b in ks)
        if together:
            m["same_person"] = False
            m["decided_by"] = (f"co-authors on {len(together)} paper(s) "
                               f"({', '.join(together[:4])}) -- two different people")

    # Corroborate each proposal. A pair where ONE key holds the supervision
    # record and the OTHER holds the papers is a split identity, not two
    # people -- nobody is advised under one spelling and publishes under
    # another. That is stronger evidence than the name similarity that
    # nominated the pair, and it is what a reviewer actually wants to see.
    for m in merges:
        a, b = m["keys"]
        pa, pb = people[a], people[b]
        notes = []
        for x, y, xk, yk in ((pa, pb, a, b), (pb, pa, b, a)):
            if x.get("relationship") and not x.get("works") and y.get("works"):
                notes.append(f"{xk} holds the supervision record "
                             f"({x['relationship']}) with no papers; {yk} holds "
                             f"{len(y['works'])} papers with no relationship")
        if notes:
            m["evidence"] = notes
            m["confidence"] = "split identity -- supervision and papers are under different keys"
        elif not pa.get("works") or not pb.get("works"):
            m["confidence"] = "one key has no papers at all"
        else:
            m["confidence"] = "both keys have papers -- check these are not two people"

    # Apply confirmed merges. A pair is only collapsed when same_person is
    # explicitly true -- never on the evidence alone, which can refute a
    # merge but cannot confirm one. James confirmed all 14 on 261221.
    confirmed = [m for m in merges if m.get("same_person") is True]
    if confirmed:
        # Union-find, because the Chou identity spans three keys and merging
        # them pairwise in sequence would leave a dangling key behind.
        parent: dict[str, str] = {}

        def find(x):
            parent.setdefault(x, x)
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for m in confirmed:
            a, b = (find(k) for k in m["keys"])
            if a != b:
                # Canonical = the MORE specific spelling (more initials), so
                # `chou-bsh` wins over `chou-b` and the key keeps its meaning.
                keep, drop = sorted((a, b), key=lambda k: -len(k.rsplit("-", 1)[1]))
                parent[drop] = keep

        groups: dict[str, list[str]] = collections.defaultdict(list)
        for k in list(people):
            groups[find(k)].append(k)
        merged: dict[str, dict] = {}
        for keep, members in groups.items():
            base = dict(people[keep])
            base["key"] = keep
            for other in members:
                if other == keep:
                    continue
                o = people[other]
                base["spellings"] = list(base.get("spellings", [])) + list(o.get("spellings", []))
                base["works"] = list(base.get("works", [])) + list(o.get("works", []))
                base["full_name"] = base.get("full_name") or o.get("full_name")
                base["relationship"] = base.get("relationship") or o.get("relationship")
                base["supervision"] = base.get("supervision") or o.get("supervision")
                if o.get("role") == "self" or not base.get("role"):
                    base["role"] = o.get("role") or base.get("role")
                base.setdefault("merged_from", []).append(other)
            merged[keep] = base
        people = merged

    for p in people.values():
        p["spellings"] = sorted(set(p["spellings"]))
        p["works"] = sorted(set(p["works"]))
        p["role"] = p["role"] or "collaborator"
        # Merging two people with no relationship writes an explicit None,
        # which reads as "known to have none" rather than "not recorded".
        for k in ("relationship", "supervision", "full_name"):
            if p.get(k) is None:
                p.pop(k, None)
    return {"people": dict(sorted(people.items())),
            "proposed_merges_PENDING_REVIEW": merges}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--cv-records", type=pathlib.Path, default=pathlib.Path("build/cv-records.json"))
    ap.add_argument("--config", type=pathlib.Path, required=True)
    ap.add_argument("--activities", type=pathlib.Path,
                    default=pathlib.Path("build/cv-activities.json"))
    ap.add_argument("--site-yaml", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/people/public/roster.yaml"))
    a = ap.parse_args(argv)

    recs = json.loads(a.cv_records.read_text())
    cfg = load_mapping(a.config)
    import json as _j
    acts = _j.loads(a.activities.read_text()) if a.activities.is_file() else []
    prior_doc = load_mapping(a.out) if a.out.is_file() else {}
    decisions = {tuple(sorted(m["keys"])): {k: m[k] for k in ("same_person", "confirmed_by")
                                            if k in m}
                 for m in (prior_doc.get("proposed_merges_PENDING_REVIEW") or [])
                 if m.get("same_person") is not None}
    site_names: list[str] = []
    if a.site_yaml and a.site_yaml.is_file():
        for r in load_mapping(a.site_yaml)["publications"]:
            for nm in re.split(r",\s*(?:and\s+)?|\s+and\s+", str(r.get("authors") or "")):
                nm = nm.replace("**", "").strip().rstrip("*")
                if nm:
                    site_names.append(nm)
    data = build(recs, cfg, acts, decisions, site_names)

    prior = load_mapping(a.out) if a.out.is_file() else {}
    decided = {tuple(m["keys"]): m for m in (prior.get("proposed_merges_PENDING_REVIEW") or [])
               if m.get("same_person") is not None}
    for m in data["proposed_merges_PENDING_REVIEW"]:
        if tuple(m["keys"]) in decided:
            m["same_person"] = decided[tuple(m["keys"])]["same_person"]

    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100))

    rels = collections.Counter(p.get("relationship", "-") for p in data["people"].values())
    print(f"  supervision: " + "  ".join(f"{k}:{v}" for k, v in rels.most_common() if k != "-"))
    roles = collections.Counter(p["role"] for p in data["people"].values())
    print(f"  {a.out}")
    print(f"  {len(data['people'])} people   " + "  ".join(f"{k}:{v}" for k, v in roles.most_common()))
    print(f"  {sum(1 for p in data['people'].values() if len(p['spellings']) > 1)} with multiple spellings")
    pend = [m for m in data["proposed_merges_PENDING_REVIEW"] if m["same_person"] is None]
    print(f"  {len(pend)} proposed merge(s) pending review:")
    for m in pend[:12]:
        print(f"    {m['keys'][0]:18s} vs {m['keys'][1]:18s}  {m['spellings']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
