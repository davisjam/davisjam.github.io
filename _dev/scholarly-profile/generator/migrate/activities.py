"""Write records for the remaining CV types: talks, teaching, awards,
supervision and impact statements.

Phase 7's second half. These differ from publications in one respect that
shapes the whole file: they have NO website counterpart to join against.
The site's teaching and service pages are generated from separately authored
YAML that describes them in prose, not as records. So this is a one-way
migration, and anything it cannot derive stays absent rather than guessed.

Supervision records carry the chair-versus-member distinction, because that
is the fact that put another advisor's thesis on the publications page when
it was lost. It comes from the CV subheading, not from inference.
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "ingest"))
import roster as roster_mod               # noqa: E402  (path set above)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (ActivityRecord, ActivityType,   # noqa: E402  (path set above)
                     RecordKey, load_cv_activities, load_roster)
from _keys import STOPWORDS, slug   # noqa: E402  (path set above)


# CV macro -> the record type it becomes, and the directory it lands in.
KIND: dict[str, tuple[ActivityType, str]] = {
    "FullTalkEntry": ("talk", "talks"),
    "FullTalkEntryRenderedShort": ("talk", "talks"),
    "TeachingEntry": ("course", "teaching"),
    "OneLineAwardEntry": ("award", "awards"),
    "ImpactEntry": ("impact", "impact"),
    "CurrentThesisSupervision": ("supervision", "supervision"),
    "ShortMentoringEntry": ("mentoring", "supervision"),
}



def make_key(rec: ActivityRecord, kind: ActivityType) -> RecordKey:
    base = rec.get("who") or rec.get("course") or rec.get("title") or rec.get("award") or kind
    words = [w for w in re.findall(r"[A-Za-z]{3,}", str(base)) if w.lower() not in STOPWORDS]
    lead = slug("".join(words[:2])) or kind
    yr = re.search(r"\b(20\d{2})\b", str(rec.get("year") or rec.get("when") or ""))
    return RecordKey(f"{lead}{yr.group(1) if yr else 'nd'}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--activities", type=pathlib.Path,
                    default=pathlib.Path("build/cv-activities.json"))
    ap.add_argument("--roster", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/people/public/roster.yaml"))
    ap.add_argument("--profile", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam"))
    a = ap.parse_args(argv)

    roster = load_roster(a.roster)
    acts = load_cv_activities(a.activities)

    buckets: dict[str, dict[RecordKey, ActivityRecord]] = collections.defaultdict(dict)
    unhandled: collections.Counter[str] = collections.Counter()
    for act in acts:
        raw_kind = act.get("kind", "")
        mapped = KIND.get(raw_kind)
        if not mapped:
            unhandled[raw_kind] += 1
            continue
        kind, folder = mapped
        # Every CV field but `kind`, in the CV's own key order -- the records
        # are dumped with `sort_keys=False`, so field order is file content.
        rec: ActivityRecord = {}
        for field, value in act.items():
            if field != "kind":
                rec[field] = value
        rec["type"] = kind

        # A supervision record names a PERSON, so it points at a roster key
        # the way an author slot does -- and carries chair-vs-member, which
        # is the fact that matters and the one that was lost before.
        if kind in ("supervision", "mentoring") and "who" in rec and rec["who"]:
            who = re.split(r",", re.sub(r"\(.*?\)", "", rec["who"]))[0]
            who = who.replace("Dr. ", "").strip()
            if who:
                person = roster_mod.key_for(who)
                rec["person"] = person
                rec["name"] = who
                if person not in roster:
                    rec["unresolved_name"] = who
        if "subsection" in rec and rec["subsection"]:
            rel = roster_mod.supervision_relationship(rec["subsection"])
            if rel:
                rec["relationship"] = rel

        key = make_key(rec, kind)
        d = buckets[folder]
        if key in d:
            key = RecordKey(f"{key}-{sum(1 for k in d if k.startswith(key)) + 1}")
        d[key] = {"key": key, **rec}

    total = 0
    for folder, recs in sorted(buckets.items()):
        out = a.profile / folder / "public"
        out.mkdir(parents=True, exist_ok=True)
        for f in out.glob("*.yaml"):
            f.unlink()
        for key, rec in sorted(recs.items()):
            (out / f"{key}.yaml").write_text(
                yaml.safe_dump(rec, sort_keys=False, allow_unicode=True, width=110))
        total += len(recs)
        kinds = collections.Counter(r["type"] for r in recs.values() if "type" in r)
        print(f"  {folder + '/':14s} {len(recs):4d}  {dict(kinds)}")

    rel = collections.Counter(r["relationship"]
                              for r in buckets.get("supervision", {}).values()
                              if "relationship" in r and r["relationship"])
    print(f"\n  {total} records written")
    print(f"  supervision with a relationship: {dict(rel)}")
    unres = [r["name"] for recs in buckets.values() for r in recs.values()
             if r.get("unresolved_name") and "name" in r]
    print(f"  people not in the roster: {len(unres)} {unres[:4]}")
    if unhandled:
        print(f"  macros not migrated: {dict(unhandled)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
