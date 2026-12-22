"""Run the whole ingest pipeline, in order, with the paths wired up.

Six scripts with long path arguments is a pipeline nobody can re-run from
memory, which quietly breaks the promise the ingests are built on: drop in a
new sheet or a new CV, re-run, everything follows. This is that one command.

    python3 build.py                 # run everything
    python3 build.py --only cv       # one stage
    python3 build.py --list          # what the stages are

Stages are ordered by dependency, not preference: the venue registry is built
from the CV records, and the alias proposal reads the registry, so a stage
that fails stops the ones downstream of it rather than running them against
stale inputs.

Sources live outside this directory for now -- the CV in its own Overleaf
checkout, the tenure data in its repo. Those paths are the ONLY thing here
that will change when this becomes its own repository, which is why they are
named once at the top rather than threaded through each call.
"""

from __future__ import annotations

import argparse
import dataclasses
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent

# The three external sources. A missing one is reported per stage rather than
# aborting the run -- the publication stages do not need the tiering sheet.
# A git checkout of the Overleaf CV repo (git.overleaf.com/5db5d22c...).
# This becomes a submodule when the monorepo is split out; until then it is a
# plain clone that `git pull` keeps current. It lived in a scratch directory
# first, which meant the pipeline would have stopped re-running the moment
# that directory was cleaned -- exactly the promise these ingests make.
CV_TEX = pathlib.Path("/Users/davisjam/Downloads/davis-cv/JamesDavis_CV.tex")
TENURE = pathlib.Path("/Users/davisjam/Downloads/purdue-tenure-packet-generator/database")
SITE_DATA = pathlib.Path("/Users/davisjam/Downloads/davis-web/data")
SITE_REPO = HERE.parent.parent
# The website data as it was BEFORE the cutover, pinned inside the project.
# The exporters carry not-yet-migrated editorial fields from it, and they WRITE
# to the live data -- so pointing them at the live file made them read their
# own output and erode a few more fields on every run (8 changed, then 126,
# then three omit_from_page flags gone). A pinned input cannot move underneath
# the pipeline.
SITE_REFERENCE = HERE / "profiles/davisjam/_site-reference"
TIERING_XLSX = pathlib.Path("/Users/davisjam/Downloads/computer_engineering_tiering-2025.xlsx")


@dataclasses.dataclass
class Stage:
    name: str
    what: str
    argv: list[str]
    needs: list[pathlib.Path]


STAGES = [
    Stage("cv", "publication records from the CV",
          ["generator/ingest/cv_source.py", str(CV_TEX), "--out", "build/cv-records.json"],
          [CV_TEX]),
    Stage("venues", "venue registry with per-year acceptance stats",
          ["generator/ingest/venues.py"], [HERE / "build/cv-records.json"]),
    Stage("activities", "mentoring, talks, teaching, awards, impact",
          ["generator/ingest/activities.py", str(CV_TEX)], [CV_TEX]),
    Stage("roster", "person roster, one identity per human",
          ["generator/ingest/roster.py", "--config", str(TENURE / "config.yaml"),
           "--site-yaml", str(SITE_REFERENCE / "publications.yaml")],
          [TENURE / "config.yaml", HERE / "build/cv-activities.json"]),
    # The activities MIGRATION, absent from this list for the same reason the
    # publication one was: it was run by hand. 150 records -- talks, awards,
    # supervision, teaching, impact -- were therefore only ever as fresh as
    # someone's memory.
    Stage("activity-records", "talks, awards, supervision, teaching, impact records",
          ["generator/migrate/activities.py"],
          [HERE / "build/cv-activities.json",
           HERE / "profiles/davisjam/people/public/roster.yaml"]),
    Stage("grants", "grant records from the CV",
          ["generator/ingest/grants.py", str(CV_TEX),
           "--funding", str(SITE_REFERENCE / "funding.yaml"),
           "--non-scholar", str(TENURE / "non-scholar-work.yaml")],
          [CV_TEX]),
    Stage("tiering", "Purdue venue tiering (PRIVATE output)",
          ["generator/ingest/purdue_tiering.py", str(TIERING_XLSX)],
          [TIERING_XLSX]),
    Stage("aliases", "venue alias proposals + track policy",
          ["generator/ingest/venue_match.py",
           "--venues-from-config", str(TENURE / "config.yaml")],
          [HERE / "profiles/davisjam/venues/private/purdue.yaml"]),
    Stage("reconcile", "three-way CV / site / bib comparison",
          ["generator/ingest/reconcile.py",
           "--site-yaml", str(SITE_REFERENCE / "publications.yaml"),
           "--bib", str(TENURE / "my_papers_full.bib")],
          [SITE_REFERENCE / "publications.yaml"]),
    # The publication MIGRATION was missing from this list for its whole life,
    # and that omission is why two defects reached Overleaf. Every stage below
    # reads `profiles/.../publications/public/`, so with the migration run only
    # by hand, a full build happily regenerated the website data, the packet bib
    # and the coverage report from whatever records the last MANUAL run left --
    # and reported fourteen green stages while doing it. The coverage floors
    # could not see it either: they count the records on disk, so a stale tree
    # passes every floor.
    #
    # Needs `aliases` and `roster` ahead of it, hence the position.
    Stage("publications", "one record per publication, three sources joined",
          ["generator/migrate/publications.py",
           "--site-yaml", str(SITE_REFERENCE / "publications.yaml")],
          [HERE / "build/cv-records.json",
           HERE / "profiles/davisjam/people/public/roster.yaml"]),
    Stage("grant-records", "one record per grant, CV joined to the website",
          ["generator/migrate/grants.py", "--funding", str(SITE_REFERENCE / "funding.yaml")],
          [HERE / "build/cv-grants.json"]),
    Stage("site-pubs", "website publication data, from the records",
          ["generator/export/site_publications.py",
           "--reference", str(SITE_REFERENCE / "publications.yaml"),
           "--out", "build/site-publications.yaml"],
          [HERE / "profiles/davisjam/publications/public"]),
    Stage("site-funding", "website funding data, from the grant records",
          ["generator/export/site_funding.py",
           "--reference", str(SITE_REFERENCE / "funding.yaml"),
           "--out", "build/site-funding.yaml"],
          [HERE / "profiles/davisjam/grants/public"]),
    Stage("packet-bib", "tenure packet BibTeX, from the records",
          ["generator/export/packet_bib.py"],
          [HERE / "profiles/davisjam/publications/public"]),
    # Writes to build/, never over the Overleaf checkout: pushing the CV is a
    # deliberate act, not a side effect of running the pipeline. Its absence
    # from this list is the other half of why a broken CV shipped -- the .tex
    # was regenerated by hand, so a fix to the exporter looked like it had not
    # worked when in fact it had never run.
    Stage("cv-export", "the CV's publication blocks, from the records",
          ["generator/export/cv_tex.py", str(CV_TEX),
           "--out", "build/cv-regenerated.tex"],
          [CV_TEX, HERE / "profiles/davisjam/publications/public"]),
    # Puts the staged artifacts where Jekyll reads them. Was a hand-run `cp`,
    # and the live file had silently drifted eight entries from the generated
    # one.
    #
    # --dry-run until the website's own publications-page generator is
    # reconciled. Installing the generated data makes that generator's SECTION
    # FILTER drop ~20 records it previously rendered, which OBL-PUBS-001
    # catches as "in the record but not on the page". The records and the
    # staged artifact are correct; what is not yet settled is which sections
    # the page shows, and that is a decision about the website rather than
    # about the data.
    #
    # Reporting the delta every build is most of the value: the drift that
    # started all this was invisible precisely because nothing compared the
    # two. Drop the flag once the filter is reconciled.
    Stage("install-site", "report the website-data delta (install is --dry-run)",
          ["generator/export/install_site_data.py", "--site-data", str(SITE_DATA),
           "--dry-run"],
          [HERE / "build/site-publications.yaml", HERE / "build/site-funding.yaml"]),
    Stage("coverage", "coverage floors -- a clean run that lost data is a failure",
          ["generator/gate/coverage.py"], [HERE / "build/cv-records.json"]),
    Stage("privacy", "confidentiality gate (must pass before publishing)",
          ["generator/gate/no_private_tracked.py", "--repo", str(SITE_REPO)], []),
]


def run(stage: Stage, quiet: bool) -> tuple[bool, float]:
    missing = [p for p in stage.needs if not p.exists()]
    if missing:
        print(f"  SKIP  {stage.name:10s} missing input: {missing[0]}")
        return True, 0.0
    t0 = time.monotonic()
    r = subprocess.run([sys.executable] + stage.argv, cwd=HERE,
                       capture_output=True, text=True, timeout=900)
    dt = time.monotonic() - t0
    ok = r.returncode == 0
    print(f"  {'ok  ' if ok else 'FAIL'}  {stage.name:10s} {dt:5.1f}s  {stage.what}")
    if not quiet or not ok:
        for line in (r.stdout or "").splitlines():
            if line.strip():
                print(f"       {line}")
        if not ok:
            for line in (r.stderr or "").splitlines()[-12:]:
                print(f"       ! {line}")
    return ok, dt


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--only", action="append", help="run just this stage (repeatable)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="only show stage lines")
    a = ap.parse_args(argv)

    if a.list:
        for s in STAGES:
            print(f"  {s.name:10s} {s.what}")
        return 0

    chosen = [s for s in STAGES if not a.only or s.name in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        unknown = set(a.only) - {s.name for s in STAGES}
        raise SystemExit(f"unknown stage(s): {sorted(unknown)}")

    print(f"  pipeline: {len(chosen)} stage(s)\n")
    failed: list[str] = []
    total = 0.0
    for s in chosen:
        ok, dt = run(s, a.quiet)
        total += dt
        if not ok:
            failed.append(s.name)
            # Downstream stages consume this stage's output; running them now
            # would compare against stale files and report a false success.
            print(f"       (stopping: later stages read this stage's output)")
            break

    print(f"\n  {len(chosen) - len(failed)}/{len(chosen)} stage(s) in {total:.1f}s"
          + (f" -- FAILED: {', '.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
