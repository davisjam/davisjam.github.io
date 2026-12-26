"""Run the whole ingest pipeline, in order, with the paths wired up -- and BE
the pipeline's data-flow model while doing it.

Six scripts with long path arguments is a pipeline nobody can re-run from
memory, which quietly breaks the promise the ingests are built on: drop in a
new sheet or a new CV, re-run, everything follows. This is that one command.

    python3 build.py                   # run everything
    python3 build.py --only cv         # one stage
    python3 build.py --list            # what the stages are
    python3 build.py --graph           # the data-flow graph, as text
    python3 build.py --write-diagram   # regenerate the README's diagram

Stages are ordered by dependency, not preference: the venue registry is built
from the CV records, and the alias proposal reads the registry, so a stage
that fails stops the ones downstream of it rather than running them against
stale inputs.

Sources live outside this directory for now -- the CV in its own Overleaf
checkout, the tenure data in its repo. Those paths are the ONLY thing here
that will change when this becomes its own repository, which is why they are
named once at the top rather than threaded through each call.

## The stage table is the model

`STAGES` is not a convenience list; it is the declared data-flow graph, and
three things read it as one:

  * `run()`                     -- executes it
  * `mermaid_dataflow()`        -- draws it, into the README
  * `tests/test_pipeline_model.py` -- checks each declaration against the AST
                                   of the script it describes, and checks the
                                   ORDER closes

That is the whole reason `writes` exists alongside `needs`. With inputs
declared and outputs not, the graph has no edges: nothing could say whether a
stage's input is produced upstream or merely *present*, and "merely present"
is how `migrate/publications.py` stayed out of this list for the project's
whole life while every `needs` path existed anyway -- left behind by the last
hand-run. The one mechanism that could have caught it was satisfied by the
staleness it should have detected (see `13fee22`). So the order check below
reasons about the DECLARED graph and never about the filesystem.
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

PROFILE = HERE / "profiles/davisjam"

# In-project inputs that are HAND-AUTHORED, not produced by any stage. The
# order check needs this set to tell a genuine source from a missing producer:
# without it, `title-aliases.yaml` looks exactly like an artifact whose writer
# was forgotten -- which is the failure this whole model exists to detect, so
# the two cases must not be allowed to look alike.
AUTHORED: tuple[pathlib.Path, ...] = (
    SITE_REFERENCE / "publications.yaml",
    SITE_REFERENCE / "funding.yaml",
    PROFILE / "publications/title-aliases.yaml",
    PROFILE / "publications/title-corrections.yaml",
    PROFILE / "publications/omit-from-page.yaml",
)


@dataclasses.dataclass
class Stage:
    """One step, and the slice of the data-flow graph it owns.

    `needs` are the inputs whose absence stops the stage; `writes` are the
    paths it produces. A directory in either slot means the whole directory --
    the three migrations clear and rewrite theirs, so the unit really is the
    directory and not a file within it.
    """

    name: str
    what: str
    argv: list[str]
    needs: list[pathlib.Path]
    writes: list[pathlib.Path]


STAGES = [
    Stage("cv", "publication records from the CV",
          ["generator/ingest/cv_source.py", str(CV_TEX), "--out", "build/cv-records.json"],
          [CV_TEX],
          [HERE / "build/cv-records.json"]),
    Stage("venues", "venue registry with per-year acceptance stats",
          ["generator/ingest/venues.py"],
          [HERE / "build/cv-records.json"],
          [PROFILE / "venues/public/registry.yaml"]),
    Stage("activities", "mentoring, talks, teaching, awards, impact",
          ["generator/ingest/activities.py", str(CV_TEX)],
          [CV_TEX],
          [HERE / "build/cv-activities.json"]),
    # `--out` is also an INPUT here: the roster carries forward merge proposals
    # a human has reviewed, so it re-reads what it is about to replace. Declared
    # as a write only -- a stage reading its own output is not an edge in the
    # graph, and treating it as one would make every such stage look like it
    # depends on itself.
    Stage("roster", "person roster, one identity per human",
          ["generator/ingest/roster.py", "--config", str(TENURE / "config.yaml"),
           "--site-yaml", str(SITE_REFERENCE / "publications.yaml")],
          [TENURE / "config.yaml", HERE / "build/cv-records.json",
           HERE / "build/cv-activities.json", SITE_REFERENCE / "publications.yaml"],
          [PROFILE / "people/public/roster.yaml"]),
    # The activities MIGRATION, absent from this list for the same reason the
    # publication one was: it was run by hand. 150 records -- talks, awards,
    # supervision, teaching, impact -- were therefore only ever as fresh as
    # someone's memory.
    # Writes five directories, one per record kind, chosen by the `KIND` table
    # inside the script -- so `--profile` names only their common parent and
    # the five are knowable only by reading that table. They are enumerated
    # here because `profiles/davisjam` as a single declared write would claim
    # this stage owns the publications, grants, people and venues records too.
    Stage("activity-records", "talks, awards, supervision, teaching, impact records",
          ["generator/migrate/activities.py"],
          [HERE / "build/cv-activities.json",
           PROFILE / "people/public/roster.yaml"],
          [PROFILE / "talks/public", PROFILE / "teaching/public",
           PROFILE / "awards/public", PROFILE / "impact/public",
           PROFILE / "supervision/public"]),
    Stage("grants", "grant records from the CV",
          ["generator/ingest/grants.py", str(CV_TEX),
           "--funding", str(SITE_REFERENCE / "funding.yaml"),
           "--non-scholar", str(TENURE / "non-scholar-work.yaml")],
          [CV_TEX, SITE_REFERENCE / "funding.yaml",
           TENURE / "non-scholar-work.yaml"],
          [HERE / "build/cv-grants.json"]),
    Stage("tiering", "Purdue venue tiering (PRIVATE output)",
          ["generator/ingest/purdue_tiering.py", str(TIERING_XLSX)],
          [TIERING_XLSX],
          [PROFILE / "venues/private/purdue.yaml"]),
    Stage("aliases", "venue alias proposals + track policy",
          ["generator/ingest/venue_match.py",
           "--venues-from-config", str(TENURE / "config.yaml")],
          [PROFILE / "venues/private/purdue.yaml", TENURE / "config.yaml",
           PROFILE / "venues/public/registry.yaml"],
          [PROFILE / "venues/private/venue_aliases.yaml"]),
    Stage("reconcile", "three-way CV / site / bib comparison",
          ["generator/ingest/reconcile.py",
           "--site-yaml", str(SITE_REFERENCE / "publications.yaml"),
           "--bib", str(TENURE / "my_papers_full.bib")],
          [HERE / "build/cv-records.json", SITE_REFERENCE / "publications.yaml",
           TENURE / "my_papers_full.bib"],
          [HERE / "build/reconcile.json"]),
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
          [HERE / "build/cv-records.json", SITE_REFERENCE / "publications.yaml",
           PROFILE / "people/public/roster.yaml",
           PROFILE / "venues/public/registry.yaml",
           PROFILE / "publications/title-aliases.yaml"],
          [PROFILE / "publications/public"]),
    Stage("grant-records", "one record per grant, CV joined to the website",
          ["generator/migrate/grants.py", "--funding", str(SITE_REFERENCE / "funding.yaml")],
          [HERE / "build/cv-grants.json", SITE_REFERENCE / "funding.yaml"],
          [PROFILE / "grants/public"]),
    Stage("site-pubs", "website publication data, from the records",
          ["generator/export/site_publications.py",
           "--reference", str(SITE_REFERENCE / "publications.yaml"),
           "--out", "build/site-publications.yaml"],
          [PROFILE / "publications/public", PROFILE / "venues/public/registry.yaml",
           SITE_REFERENCE / "publications.yaml"],
          [HERE / "build/site-publications.yaml"]),
    Stage("site-funding", "website funding data, from the grant records",
          ["generator/export/site_funding.py",
           "--reference", str(SITE_REFERENCE / "funding.yaml"),
           "--out", "build/site-funding.yaml"],
          [PROFILE / "grants/public", SITE_REFERENCE / "funding.yaml"],
          [HERE / "build/site-funding.yaml"]),
    # `--roster` is declared by the script and never read -- see
    # MODEL_EXEMPTIONS. It is therefore NOT an input of this stage, and
    # declaring it here would make the model agree with the argument parser
    # rather than with the code.
    Stage("packet-bib", "tenure packet BibTeX, from the records",
          ["generator/export/packet_bib.py"],
          [PROFILE / "publications/public", PROFILE / "venues/public/registry.yaml"],
          [HERE / "build/packet.bib"]),
    # Writes to build/, never over the Overleaf checkout: pushing the CV is a
    # deliberate act, not a side effect of running the pipeline. Its absence
    # from this list is the other half of why a broken CV shipped -- the .tex
    # was regenerated by hand, so a fix to the exporter looked like it had not
    # worked when in fact it had never run.
    Stage("cv-export", "the CV's publication and grant blocks, from the records",
          ["generator/export/cv_tex.py", str(CV_TEX),
           "--out", "build/cv-regenerated.tex"],
          [CV_TEX, PROFILE / "publications/public",
           PROFILE / "grants/public",
           PROFILE / "venues/public/registry.yaml",
           PROFILE / "people/public/roster.yaml"],
          [HERE / "build/cv-regenerated.tex"]),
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
    # `writes` is EMPTY because of the `--dry-run` above, not because the
    # installer writes nothing: drop the flag and it writes
    # `$SITE_DATA/{publications,funding}.yaml`. The declaration describes the
    # stage AS INVOKED, which is the only thing the graph can honestly mean --
    # and it is also the reminder that the last hop to the website is still
    # switched off.
    Stage("install-site", "report the website-data delta (install is --dry-run)",
          ["generator/export/install_site_data.py", "--site-data", str(SITE_DATA),
           "--site-data", str(SITE_REPO / "_dev/data"), "--dry-run"],
          [HERE / "build/site-publications.yaml", HERE / "build/site-funding.yaml",
           SITE_DATA],
          []),
    # The floors read five artifacts, named as strings in the gate's own
    # `FLOORS`/`YAML_FLOORS` tables. Declaring only `cv-records.json` -- which
    # is what this said -- understated the stage's dependencies by four, and an
    # under-declared input is how a gate comes to run against a file nothing
    # regenerated.
    Stage("coverage", "coverage floors -- a clean run that lost data is a failure",
          ["generator/gate/coverage.py"],
          [HERE / "build/cv-records.json", HERE / "build/cv-activities.json",
           HERE / "build/cv-grants.json", PROFILE / "venues/public/registry.yaml",
           PROFILE / "people/public/roster.yaml"],
          []),
    # The only check that looks at the artifact a VISITOR downloads. Everything
    # else reads the .tex or the records, which is how the served PDF came to be
    # a month out of date with nothing reporting it.
    Stage("published-cv", "the served CV PDF matches the CV this project builds",
          ["generator/gate/published_cv_current.py",
           "--published", str(SITE_REPO / "files/professional/JamesDavis-CV.pdf"),
           "--records", "build/cv-records.json"],
          [SITE_REPO / "files/professional/JamesDavis-CV.pdf",
           HERE / "build/cv-records.json"],
          []),
    Stage("privacy", "confidentiality gate (must pass before publishing)",
          ["generator/gate/no_private_tracked.py", "--repo", str(SITE_REPO)],
          [SITE_REPO],
          []),
    # DoD 7. These two run LAST, and that position is the answer to the Epic's
    # §G-2: a red suite must fail the build, but it must not stand between the
    # author and a CV regeneration. Running them after the pipeline gives both
    # -- the artifacts are produced, and `python3 build.py` still exits 1.
    #
    # §G-2 proposed a separate "non-blocking for --only" mode. That mechanism
    # is unnecessary: `--only cv` does not select these stages at all, so they
    # are already non-blocking there, and `--only tests` means the author asked
    # for them. A mode flag would have been dead code with a test behind it.
    #
    # `tools/typecheck.py` rewrites `tools/typecheck-ceiling.json` when the
    # count FALLS, which is a write this table does not declare: it is the
    # ratchet's own state rather than pipeline data, it is `tools/`-local, and
    # at a ceiling of 0 it cannot fire at all.
    Stage("typecheck", "pyright, held to a ceiling that only ever falls",
          ["tools/typecheck.py"], [], []),
    Stage("tests", "the whole suite -- a build cannot pass while it is red",
          ["-m", "pytest", "-q"], [], []),
]

# Path parameters the static checker cannot decide, each with the reason. A
# parameter it cannot place and that is NOT listed here is a finding -- so an
# indirection added later, or a new parameter, surfaces rather than silently
# widening the undecidable set. Keyed `(stage, argparse flag)`.
#
# This table is the honest half of the check: a path composed at run time is
# genuinely not knowable from the source, and a checker that pretended
# otherwise would be the fourth gate in this project to report a confident
# falsehood.
MODEL_EXEMPTIONS: dict[tuple[str, str], str] = {
    ("install-site", "--site-data"):
        "repeatable, so the script consumes it by ITERATION and each "
        "destination is a loop variable -- unplaceable by static reading for "
        "the same reason a list parameter always is. Both destinations are "
        "named in the stage's argv and the delta is reported per directory, "
        "so nothing is hidden; what the model cannot see is which of the two "
        "a given write lands in, because the answer is both",
    ("activity-records", "--profile"):
        "names only the common parent of five output directories, which the "
        "script picks from its KIND table through a local variable; the five "
        "are enumerated in `writes` instead",
    ("coverage", "--root"):
        "`.`, a cwd anchor rather than a data path -- the artifacts it is "
        "joined to are the strings in the gate's FLOORS tables",
    ("privacy", "--repo"):
        "the git work tree, handed to `git ls-files` through a local rather "
        "than opened -- an index query is not a read of a data artifact, and "
        "the path is an ANCESTOR of this project besides",
    ("privacy", "--profiles"):
        "an `rglob` over the whole record tree, not a dependency on one "
        "artifact; declaring it would make this gate depend on every stage",
    ("privacy", "--artifacts"):
        "an `rglob` over the whole `build/` tree, same reason",
    ("packet-bib", "--roster"):
        "FINDING, not a design decision: the parameter is parsed and never "
        "read (`grep -n roster generator/export/packet_bib.py` returns only "
        "the two add_argument lines). The exporter annotates authors from the "
        "records' own `authors` field, so the roster is vestigial -- but the "
        "default advertises a dependency that does not exist. Delete the "
        "parameter or use it; that file is not this model's to edit.",
}


# --------------------------------------------------------------------------
# the model, queried
#
# Everything below derives from `STAGES` and nothing restates it. The test
# suite and the README diagram are both consumers, which is the point: a fact
# that two things read must have exactly one place it is written.
# --------------------------------------------------------------------------

# The layer a stage belongs to, read from where its script lives rather than
# declared. `ingest -> migrate -> export -> gate` is the layer model, and a
# stage cannot claim a layer its script is not in.
LAYERS: tuple[str, ...] = ("ingest", "migrate", "export", "gate", "check")

LAYER_WHAT: dict[str, str] = {
    "ingest": "ingest -- faithful transcription, no matching",
    "migrate": "migrate -- identity decided here",
    "export": "export -- each owns its rendering",
    "gate": "gate -- a clean run that lost data is a failure",
    "check": "check -- the build cannot pass while these are red",
}


def stage_named(name: str) -> Stage:
    for s in STAGES:
        if s.name == name:
            return s
    raise KeyError(name)


def layer_of(stage: Stage) -> str:
    """`ingest` / `migrate` / `export` / `gate`, or `check` for the two stages
    that run a checker rather than a pipeline script."""
    script = stage.argv[0]
    for layer in LAYERS:
        if script.startswith(f"generator/{layer}/"):
            return layer
    return "check"


def is_internal(path: pathlib.Path) -> bool:
    """Inside the project, i.e. something the pipeline could in principle
    produce. `SITE_REPO` is an ANCESTOR of the project and therefore external,
    which is the answer the graph wants: the git work tree is not an artifact."""
    return path.is_relative_to(HERE)


def _covers(write: pathlib.Path, need: pathlib.Path) -> bool:
    """`write` produces `need`: the same path, or a directory containing it.

    One-directional on purpose. The symmetric version reads "these two paths
    overlap", and under it `SITE_REPO` -- an ANCESTOR of this whole project --
    is produced by whichever stage wrote last, so the privacy gate came out
    downstream of `cv-export`. An ancestor of an artifact is not a product of
    the stage that wrote it.
    """
    return need == write or need.is_relative_to(write)


def rel_path(path: pathlib.Path) -> str:
    return str(path.relative_to(HERE)) if is_internal(path) else str(path)


def _label(path: pathlib.Path) -> str:
    """A short name for a diagram node or edge.

    Three components rather than two when the second-to-last is `public` or
    `private`, because `public/registry.yaml` and `public/roster.yaml` lose the
    only part that says which record type they hold.
    """
    if not is_internal(path):
        return path.name
    parts = path.relative_to(HERE).parts
    n = 3 if len(parts) > 2 and parts[-2] in ("public", "private") else 2
    return "/".join(parts[-n:])


def writer_of(path: pathlib.Path, before: int | None = None) -> str | None:
    """The LAST stage before index `before` that writes `path`, or None.

    Last rather than first because a path written twice is last-writer-wins at
    run time, and the graph should say what the run does.
    """
    found: str | None = None
    for i, s in enumerate(STAGES):
        if before is not None and i >= before:
            break
        if any(_covers(w, path) for w in s.writes):
            found = s.name
    return found


def sources() -> list[pathlib.Path]:
    """Every input no stage produces: the external checkouts plus the
    hand-authored files in `AUTHORED`."""
    out: list[pathlib.Path] = []
    for s in STAGES:
        for n in s.needs:
            if writer_of(n) is None and n not in out:
                out.append(n)
    return out


def order_findings() -> list[str]:
    """Inputs that the DECLARED graph cannot account for.

    Three shapes, and the middle one is the defect this model was built for:

      * nothing in the pipeline writes it and it is neither external nor
        declared `AUTHORED` -- i.e. a producer that is missing from `STAGES`,
        which is precisely how `migrate/publications.py` hid for a year;
      * a LATER stage writes it, so a full run feeds this stage the PREVIOUS
        run's file;
      * a stage declares an input it also writes, which is the read-your-own-
        output loop that eroded `omit_from_page`.

    Reasons about declarations only. `pathlib.Path.exists` is deliberately not
    called anywhere in here: the existence check is the mechanism that
    certified a stale tree as fresh, so a successor to it that consulted the
    filesystem would inherit the same blindness.
    """
    findings: list[str] = []
    for i, s in enumerate(STAGES):
        for n in s.needs:
            if any(_covers(w, n) or _covers(n, w) for w in s.writes):
                findings.append(
                    f"{s.name}: declares {rel_path(n)} as both an input and an "
                    f"output -- an exporter that reads what it writes carries "
                    f"forward only the fields that survived the last run")
                continue
            if not is_internal(n) or n in AUTHORED:
                continue
            if writer_of(n, before=i) is not None:
                continue
            later = writer_of(n)
            if later is not None:
                findings.append(
                    f"{s.name}: needs {rel_path(n)}, which stage {later!r} writes "
                    f"LATER -- a full run feeds this stage the previous run's "
                    f"file, and nothing says so")
            else:
                findings.append(
                    f"{s.name}: needs {rel_path(n)}, which NO stage writes. Either "
                    f"its producer is missing from STAGES -- the defect this "
                    f"check exists for -- or it is hand-authored and belongs "
                    f"in AUTHORED")
    return findings


def edges() -> list[tuple[str, str, list[str]]]:
    """(producing stage, consuming stage, the artifacts on that edge)."""
    out: dict[tuple[str, str], list[str]] = {}
    for i, s in enumerate(STAGES):
        for n in s.needs:
            w = writer_of(n, before=i)
            if w is None:
                continue
            out.setdefault((w, s.name), []).append(_label(n))
    return [(a, b, labels) for (a, b), labels in out.items()]


# --------------------------------------------------------------------------
# the model, drawn
#
# DoD 6. The README used to carry a hand-drawn diagram, which is a diagram that
# can depict a pipeline the code no longer has -- and for most of this
# project's life it did exactly that, because two of the stages it showed were
# not in `STAGES` at all. This renders the same picture from the declarations
# the runner uses, so the two cannot disagree.
# --------------------------------------------------------------------------

README = HERE / "README.md"
DIAGRAM_BEGIN = "<!-- BEGIN GENERATED: data-flow -->"
DIAGRAM_END = "<!-- END GENERATED: data-flow -->"


def node_id(prefix: str, name: str) -> str:
    return prefix + "".join(c if c.isalnum() else "_" for c in name)


def _source_ids() -> dict[pathlib.Path, str]:
    """Node id per source, short and collision-free.

    Keyed off the display label rather than the full path -- an absolute
    `/Users/.../purdue-tenure-packet-generator/database/config.yaml` makes a
    90-character mermaid identifier that no reader of the generated block can
    skim. Labels are not guaranteed unique (two `config.yaml` in different
    checkouts would collide), so a repeat gets a numeric suffix instead of
    silently merging two sources into one node.
    """
    out: dict[pathlib.Path, str] = {}
    used: dict[str, int] = {}
    for p in sources():
        base = node_id("x_", _label(p))
        used[base] = used.get(base, 0) + 1
        out[p] = base if used[base] == 1 else f"{base}_{used[base]}"
    return out


def mermaid_dataflow() -> str:
    """The stage graph as mermaid: sources, one subgraph per layer, outputs.

    Stage-to-stage edges labelled with the artifact that joins them, because
    the artifact is what a reader needs in order to check the picture against
    the tree. Deterministic: stage order throughout, never a set iteration.
    """
    lines = ["flowchart LR"]

    # Sources: every input nothing produces, external checkouts and authored
    # files alike. A source that is authored INSIDE the tree gets said so --
    # "hand-maintained" is a property of the file, not of where it lives.
    src = _source_ids()
    if src:
        lines.append('  subgraph sources["Sources -- hand-authored"]')
        for p, node in src.items():
            kind = "authored" if is_internal(p) else "external"
            lines.append(f'    {node}["{_label(p)}<br/><i>{kind}</i>"]')
        lines.append("  end")

    for layer in LAYERS:
        members = [s for s in STAGES if layer_of(s) == layer]
        if not members:
            continue
        lines.append(f'  subgraph {layer}["{LAYER_WHAT[layer]}"]')
        for s in members:
            lines.append(f'    {node_id("s_", s.name)}["{s.name}"]')
        lines.append("  end")

    # Terminal outputs, one node per stage rather than one per file: five
    # activity-record directories as five nodes would bury the flow they are
    # the end of.
    for s in STAGES:
        terminal = [w for w in s.writes if not any(
            any(_covers(w, n) for n in c.needs) for c in STAGES if c is not s)]
        if terminal:
            label = "<br/>".join(_label(w) for w in terminal)
            lines.append(f'  {node_id("o_", s.name)}[/"{label}"/]')
            lines.append(f'  {node_id("s_", s.name)} --> {node_id("o_", s.name)}')

    for s in STAGES:
        for n in s.needs:
            if writer_of(n, before=STAGES.index(s)) is None:
                lines.append(f'  {src[n]} --> {node_id("s_", s.name)}')
    for producer, consumer, labels in edges():
        joined = "<br/>".join(labels)
        lines.append(f'  {node_id("s_", producer)} -->|"{joined}"| '
                     f'{node_id("s_", consumer)}')
    return "\n".join(lines)


def diagram_block() -> str:
    """The whole README section, markers and provenance banner included.

    The banner names the emitter and the regeneration command, because the
    first thing anyone does to a diagram they disagree with is edit it.
    """
    return "\n".join([
        DIAGRAM_BEGIN,
        "<!-- GENERATED from the STAGES table in build.py -- do not edit by hand.",
        "     Regenerate:  python3 build.py --write-diagram",
        "     A hand edit fails tests/test_pipeline_model.py. -->",
        "",
        "```mermaid",
        mermaid_dataflow(),
        "```",
        "",
        DIAGRAM_END,
    ])


def readme_diagram() -> str | None:
    """What the README currently holds between the markers, or None if the
    markers are missing or inverted."""
    text = README.read_text()
    i, j = text.find(DIAGRAM_BEGIN), text.find(DIAGRAM_END)
    if i < 0 or j < i:
        return None
    return text[i:j + len(DIAGRAM_END)]


def write_diagram() -> bool:
    """Splice the rendered block into the README. True if it changed."""
    current = readme_diagram()
    if current is None:
        raise SystemExit(
            f"README.md has no {DIAGRAM_BEGIN} / {DIAGRAM_END} pair to write "
            f"into -- restore the markers rather than letting the diagram "
            f"become hand-maintained again")
    fresh = diagram_block()
    if current == fresh:
        return False
    README.write_text(README.read_text().replace(current, fresh))
    return True


def print_graph() -> None:
    """The data-flow graph as text, for a reader or an agent that wants the
    model without parsing mermaid."""
    for s in STAGES:
        print(f"  {s.name:17s} [{layer_of(s)}]  {s.what}")
        for n in s.needs:
            w = writer_of(n, before=STAGES.index(s))
            origin = (f"<- {w}" if w else
                      ("authored" if n in AUTHORED else
                       "external" if not is_internal(n) else "UNPRODUCED"))
            print(f"      needs  {rel_path(n):52s} {origin}")
        for w_path in s.writes:
            print(f"      writes {rel_path(w_path)}")
    bad = order_findings()
    print(f"\n  {len(STAGES)} stage(s), {len(edges())} edge(s), "
          f"{len(sources())} source(s), {len(bad)} order finding(s)")
    for f in bad:
        print(f"    {f}")


def run(stage: Stage, quiet: bool) -> tuple[bool, float]:
    # An input the pipeline PRODUCES is not optional, and a missing one is not
    # a reason to skip: it means its producer never ran. Skipping there is how
    # a partial pipeline reports a clean run -- so only a missing EXTERNAL
    # source skips, which is the case the comment at the top of this file
    # describes ("the publication stages do not need the tiering sheet").
    for p in stage.needs:
        if p.exists():
            continue
        producer = writer_of(p)
        if producer is None:
            print(f"  SKIP  {stage.name:10s} missing source: {p}")
            return True, 0.0
        print(f"  FAIL  {stage.name:10s} missing {rel_path(p)}, which stage "
              f"{producer!r} produces -- run it first")
        return False, 0.0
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
    ap.add_argument("--graph", action="store_true",
                    help="print the declared data-flow graph and stop")
    ap.add_argument("--write-diagram", action="store_true",
                    help="regenerate the README's data-flow diagram and stop")
    a = ap.parse_args(argv)

    if a.list:
        for s in STAGES:
            print(f"  {s.name:17s} {s.what}")
        return 0

    if a.graph:
        print_graph()
        return 1 if order_findings() else 0

    if a.write_diagram:
        changed = write_diagram()
        print(f"  README.md data-flow diagram: "
              f"{'rewritten' if changed else 'already current'}")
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
