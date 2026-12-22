"""The layer model, enforced: ingest -> migrate -> export -> gate.

Structural rules the type system cannot express, in the idiom the neighbouring
tenure-packet generator uses (`test_*_lint.py`). Each one here exists because
the rule it checks was violated or nearly was, not because the rule sounded
nice.

The first is the important one. `migrate/publications.py` and
`export/cv_tex.py` were never stages in `build.py`; they ran by hand for the
whole life of the project, so every "all stages green" run regenerated the
website data, the packet bibliography and the coverage report from whatever
records the last manual run had left behind. Three defects reached a CV
published on Overleaf through that gap. A stage run by hand is a stage that
goes stale, and this is the mechanical form of that sentence.
"""

from __future__ import annotations

import ast
import pathlib

import pytest

from conftest import PROJECT

GENERATOR = PROJECT / "generator"

# Scripts that transform data and therefore must be part of the pipeline.
# `ingest/` is excluded from the STAGES check only because several of its
# modules are imported as LIBRARIES by the migrations (roster, venue_match)
# rather than run as steps; every one that is a step is checked below anyway
# through the stage list resolving.
PIPELINE_DIRS = ("migrate", "export", "gate")

# Gates that are deliberately NOT build stages, with the reason. Both compile
# LaTeX or render HTML against a captured baseline, so they cost minutes and
# need a baseline that only makes sense at a human-chosen moment ("this is the
# CV I am comparing against"). Running them per build would make `build.py`
# unusable for the one-stage iteration it exists to support.
#
# The exemption is a LIST, not a rule, so adding to it is a visible decision --
# an unlisted gate outside STAGES is still a failure. This is the compromise
# that let a venue-tag defect ship: the gate existed, was correct, and nobody
# ran it. Its being listed here is the admission, not the fix; the fix is that
# the CV push procedure runs it, recorded in the Epic DoD.
MANUAL_GATES = {
    "cv_render_gate.py": "compiles two CVs against a human-chosen baseline",
    "site_render_gate.py": "renders the Jekyll site against a captured baseline",
}

# Fuzzy matchers. "Ingest never matches" is the pipeline's founding rule: the
# Purdue sheet lists FSE as both Fast Software Encryption (tier 3) and
# Foundations of Software Engineering (tier 1), so a plausible match can be off
# by two tiers in a promotion packet.
FUZZY = {"difflib", "rapidfuzz", "Levenshtein", "fuzzywuzzy", "thefuzz",
         "jellyfish", "textdistance"}


def _stage_argv() -> list[list[str]]:
    """The argv of every stage, read from build.py's AST.

    Parsed rather than imported: importing build.py runs its module-level path
    resolution, which touches the Overleaf checkout and the tiering sheet, so
    the test would fail on a machine that merely lacks a source file.
    """
    tree = ast.parse((PROJECT / "build.py").read_text())
    out: list[list[str]] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "Stage"):
            continue
        if len(node.args) < 3 or not isinstance(node.args[2], ast.List):
            continue
        argv = [a.value for a in node.args[2].elts if isinstance(a, ast.Constant)]
        out.append([str(x) for x in argv])
    return out


def _scripts(subdir: str) -> list[pathlib.Path]:
    d = GENERATOR / subdir
    return [f for f in sorted(d.glob("*.py")) if not f.name.startswith("_")] \
        if d.is_dir() else []


def test_build_py_declares_stages():
    """Guards the two tests below from passing vacuously on a parse failure."""
    assert len(_stage_argv()) >= 14, _stage_argv()


@pytest.mark.parametrize("subdir", PIPELINE_DIRS)
def test_every_pipeline_script_is_a_build_stage(subdir: str) -> None:
    """REGRESSION, and the root cause behind three defects in a published CV.

    A transform that is not in `STAGES` runs only when a human remembers to
    run it. Everything downstream still reads its output directory, so the
    pipeline reports success over stale data -- which is worse than reporting
    nothing, because it converts "nobody checked" into "checked and fine".
    """
    referenced = {arg for argv in _stage_argv() for arg in argv}
    missing = [f.name for f in _scripts(subdir)
               if f"generator/{subdir}/{f.name}" not in referenced
               and f.name not in MANUAL_GATES]
    assert not missing, (
        f"generator/{subdir}/ scripts absent from build.py STAGES: {missing} "
        f"-- a stage run by hand is a stage that goes stale")


def test_every_build_stage_resolves_to_a_file():
    """The converse: a stage naming a script that does not exist fails at run
    time, mid-pipeline, after earlier stages have already written."""
    missing: list[str] = []
    for argv in _stage_argv():
        if argv and argv[0].endswith(".py") and not (PROJECT / argv[0]).is_file():
            missing.append(argv[0])
    assert not missing, f"stages naming a nonexistent script: {missing}"


# --------------------------------------------------------------------------
# layering
# --------------------------------------------------------------------------

def _imports(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


@pytest.mark.parametrize("path", _scripts("ingest"),
                         ids=[f.stem for f in _scripts("ingest")])
def test_ingest_does_not_fuzzy_match(path: pathlib.Path) -> None:
    """*Ingest never matches.* A transcription step is faithful; identity
    decisions happen later, explicitly, with a human confirming them.

    The rule is about DECIDING identity by similarity, not about importing a
    library, so there is an escape -- and `reconcile.py` legitimately needs it:
    it nominates near-miss pairs for a human to confirm and resolves nothing,
    which is the opposite of the banned behaviour. A first draft of this lint
    banned the import outright and flagged that as a violation.

    The escape must be a marker carrying a REASON, so the next author has to
    state why rather than silence the check.
    """
    bad = _imports(path) & FUZZY
    if not bad:
        return
    src = path.read_text()
    marker = "# fuzzy-ok:"
    reason = ""
    for line in src.splitlines():
        if marker in line:
            reason = line.split(marker, 1)[1].strip()
            break
    assert reason, (
        f"{path.name} imports a fuzzy matcher {bad} with no justification -- "
        f"add `{marker} <why this resolves nothing>` if it only NOMINATES "
        f"pairs for a human")
    assert len(reason) >= 30, f"{path.name}: justification too thin: {reason!r}"


@pytest.mark.parametrize("path", _scripts("ingest"),
                         ids=[f.stem for f in _scripts("ingest")])
def test_ingest_does_not_import_downstream_layers(path: pathlib.Path) -> None:
    """An ingest that reads a migration has the dependency backwards and makes
    the stage order unenforceable."""
    src = path.read_text()
    bad = [d for d in ("migrate", "export") if f"generator/{d}" in src or f"from {d}" in src]
    assert not bad, f"{path.name} reaches into {bad}"


# --------------------------------------------------------------------------
# generated artifacts must say so
# --------------------------------------------------------------------------

@pytest.mark.parametrize("path", _scripts("export"),
                         ids=[f.stem for f in _scripts("export")])
def test_exporters_stamp_their_output_as_generated(path: pathlib.Path) -> None:
    """Every generated file carries a banner naming its emitter, so a hand-edit
    is a mistake someone can SEE rather than one they discover when the next
    build silently discards it.

    The convention was honoured by every exporter and enforced by nothing;
    `cv_tex.py` is exempt because it rewrites blocks INSIDE a hand-authored
    `.tex` -- a banner at the top would be a lie about the authored prose
    around them.
    """
    if path.name == "cv_tex.py":
        pytest.skip("rewrites blocks inside an authored .tex; a file banner "
                    "would mislabel the surrounding authored prose")
    src = path.read_text()
    # An installer copies files that are already stamped, so it VERIFIES the
    # banner rather than writing one -- which is the stronger position, and is
    # where the convention is now actually enforced.
    if "shutil.copy" in src:
        assert "GENERATED" in src, (
            f"{path.name} installs artifacts without checking they are stamped")
        return
    assert "GENERATED" in src, f"{path.name} writes output with no GENERATED banner"


@pytest.mark.parametrize("path", _scripts("gate"),
                         ids=[f.stem for f in _scripts("gate")])
def test_gates_exit_nonzero_on_findings(path: pathlib.Path) -> None:
    """A gate that reports findings and exits 0 is a report, not a gate, and
    `build.py` would march straight past it."""
    src = path.read_text()
    assert ("return 1" in src or "SystemExit" in src), \
        f"{path.name} never returns a failing exit code"


# --------------------------------------------------------------------------
# no exporter may read what it writes
# --------------------------------------------------------------------------

def test_no_stage_reads_the_file_another_stage_writes_into_site_data():
    """REGRESSION. The publication and funding exporters took the LIVE website
    data as their `--reference` -- the file the install stage then overwrites
    with their own output. So once the live data became generated, each run
    carried forward only the editorial fields that survived the previous one,
    and the set shrank every time.

    Observed, not theorised: two consecutive installs reported 8 entry-level
    changes and then 126, and all three `omit_from_page` flags were lost, which
    re-published two works a human had deliberately hidden.

    A reference must therefore be a PINNED input, never a path under the live
    site-data directory. `--site-yaml` is different and allowed: it is a real
    source the migration reads, not a baseline it carries fields from.
    """
    bad: list[tuple[str, str]] = []
    for argv in _stage_argv():
        for flag, value in zip(argv, argv[1:]):
            if flag == "--reference" and "/davis-web/data" in value:
                bad.append((argv[0], value))
    assert not bad, (
        f"exporter reading live site data as its reference: {bad} -- pin it, "
        f"or the exporter reads its own output and erodes carried fields")


def test_the_pinned_reference_exists_and_is_not_generated():
    """The pinned reference must be an AUTHORED snapshot. If someone 'updates'
    it by copying the generated file back, the loop returns with a pinned file
    as its disguise -- so the presence of a GENERATED banner in the reference
    is itself the failure."""
    ref = PROJECT / "profiles/davisjam/_site-reference"
    assert ref.is_dir(), f"no pinned reference at {ref}"
    for name in ("publications.yaml", "funding.yaml"):
        f = ref / name
        assert f.is_file(), f"pinned reference missing {name}"
        head = "".join(f.read_text().splitlines(keepends=True)[:5])
        assert "GENERATED" not in head, (
            f"{name} in the pinned reference carries a GENERATED banner -- it "
            f"has been overwritten with exporter output, which re-creates the "
            f"feedback loop it exists to break")


# --------------------------------------------------------------------------
# the one join the checker cannot make for us
# --------------------------------------------------------------------------

def test_required_field_names_exist_on_their_record_types() -> None:
    """`REQUIRED` names fields as strings; nothing checks they are real.

    Found by dispatch G9, and it is not a nicety. Two facts compose badly:

      `field in rec` narrows ONLY for a literal key, so a loop over a tuple of
      field names cannot use the guard form; and

      `rec.get("typo")` does not error under strict -- it yields `Any | None`.

    So the loops that assert over `REQUIRED` are forced onto `.get(field)`,
    which checks neither presence nor the NAME. Those field names are
    therefore invisible to pyright no matter how well the records are typed:
    rename `title` to `name` in `Publication` and every type check still
    passes while the assertion silently tests a field that no longer exists.

    This test is the only thing standing in that gap, which is why it reads
    the types rather than restating them.
    """
    import typing

    import _schema

    types = {
        "publication": _schema.Publication,
        "grant": _schema.Grant,
        "person": _schema.Person,
        "venue": _schema.Venue,
    }
    assert set(_schema.REQUIRED) == set(types), (
        f"REQUIRED covers {sorted(_schema.REQUIRED)} but this test knows "
        f"{sorted(types)} -- add the new record type here too")

    for kind, fields in _schema.REQUIRED.items():
        declared = set(typing.get_type_hints(types[kind]))
        unknown = [f for f in fields if f not in declared]
        assert not unknown, (
            f"REQUIRED[{kind!r}] names {unknown}, which {types[kind].__name__} "
            f"does not declare. Either the field was renamed and REQUIRED was "
            f"not, or REQUIRED is asserting on a field that never existed.")
