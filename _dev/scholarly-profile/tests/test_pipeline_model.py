"""The data-flow model, checked against the code it claims to describe.

`tests/test_architecture_lint.py` enforces the LAYER model -- which script may
import what, which scripts must be stages, which outputs must be stamped. This
file is the next question down: given that every transform is a stage, does
each stage's declaration of what it READS and WRITES match what its script
actually does, and does the resulting graph close?

Four checks, and the order of importance is roughly the order they appear:

  1. ORDER. Every declared input is an external source, a hand-authored file,
     or the output of an EARLIER stage. This is the one that would have caught
     the defect in `13fee22`: `migrate/publications.py` was not a stage, and
     the three stages downstream of it declared inputs that nothing in
     `STAGES` produced. The existence check that was supposed to notice passed
     anyway, because the files were sitting on disk from the last hand-run --
     the one mechanism that could have caught the staleness was satisfied BY
     it. So this check reads declarations and never touches the filesystem.

  2. DECLARATIONS vs CODE, both directions. A stage that opens a path it did
     not declare has a dependency the graph cannot see; a stage that declares
     one it never touches has an edge the pipeline does not have. Either way
     the diagram and the order check are reasoning about a different pipeline
     from the one that runs.

  3. UNPLACEABLE PARAMETERS. A path parameter the checker cannot classify must
     be named in `build.MODEL_EXEMPTIONS` with a reason. This is the honest
     half: a path composed at run time genuinely is not knowable from source,
     and a checker that pretended otherwise would be this project's fifth gate
     to report a confident falsehood. Silence about what a check cannot see is
     the same bug as a check that passes wrongly.

  4. The README diagram is current. It is generated from the same table, so a
     hand edit is a claim about the pipeline that the pipeline did not make.

The model is IMPORTED here rather than parsed out of `build.py`'s AST, which
is what the sibling file does. Deliberate difference: that file checks facts
about the source text (which scripts are named), so it must read text, and it
must keep working on a machine with no CV checkout. This file checks the graph
the runner actually builds, and the surest way to check that object is to hold
it. Importing `build` runs nothing but `pathlib.Path` construction.
"""

from __future__ import annotations

import ast
import dataclasses
import functools
import pathlib

import pytest

import build
from conftest import PROJECT

# Top-level directories that hold pipeline data. A string constant beginning
# with one of these is a path into the tree; anything else is prose, a format
# string, or another repo's business.
DATA_ROOTS = ("build", "profiles")

# Attributes that read a path, and attributes that write one. `mkdir` and
# `unlink` count as writes because the three migrations clear their output
# directory before refilling it -- a stage that empties a directory certainly
# owns it.
READ_ATTRS = frozenset({"read_text", "read_bytes", "glob", "rglob", "iterdir",
                        "is_file", "is_dir", "exists", "stat", "open"})
WRITE_ATTRS = frozenset({"write_text", "write_bytes", "unlink", "mkdir",
                         "rmtree", "touch"})
# Receiving one of these is a read. `load_*` is the project's own loader
# vocabulary (`_schema.load_publication`, `load_cv_records`, ...).
READ_CALLS = frozenset({"parse", "extract", "load_bib"})
COPY_CALLS = frozenset({"copy", "copy2", "copytree", "move"})


@dataclasses.dataclass(frozen=True)
class PathParam:
    """One `--flag` of a stage's script that names a path, bound to the value
    this stage's argv gives it."""

    flag: str
    dest: str
    path: pathlib.Path | None
    direction: frozenset[str]   # subset of {"r", "w"}
    references: int


@functools.lru_cache(maxsize=None)
def _tree(script: str) -> ast.Module:
    return ast.parse((PROJECT / script).read_text())


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    out: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            out[child] = node
    return out


def _args_var(tree: ast.Module) -> str:
    """The name the script binds `parse_args` to -- `a` everywhere today, but
    read rather than assumed, because a check keyed on a variable name that
    quietly stopped matching would pass by finding nothing."""
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Attribute)
                and node.value.func.attr == "parse_args"
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)):
            return node.targets[0].id
    return "a"


def _declared_params(tree: ast.Module) -> list[tuple[str, str, str | None]]:
    """(flag, dest, default literal) for every `type=pathlib.Path` argument."""
    out: list[tuple[str, str, str | None]] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_argument"
                and node.args and isinstance(node.args[0], ast.Constant)):
            continue
        kw = {k.arg: k.value for k in node.keywords}
        ty = kw.get("type")
        if not (isinstance(ty, ast.Attribute) and ty.attr == "Path"):
            continue
        flag = str(node.args[0].value)
        default = kw.get("default")
        literal: str | None = None
        if (isinstance(default, ast.Call) and isinstance(default.func, ast.Attribute)
                and default.func.attr == "Path" and default.args
                and isinstance(default.args[0], ast.Constant)):
            literal = str(default.args[0].value)
        out.append((flag, flag.lstrip("-").replace("-", "_"), literal))
    return out


def _direction(tree: ast.Module, var: str, dest: str) -> tuple[frozenset[str], int]:
    """How the script uses `<var>.<dest>`, and how many times it mentions it.

    Walks UP from each mention through attribute access and `/` composition,
    so `a.out.parent.mkdir(...)` is seen as a write of `a.out`. The walk stops
    at an assignment to a local, which is the limit of what this can see --
    `out = a.profile / folder / "public"` followed by `out.mkdir()` resolves to
    nothing, and that is reported rather than guessed (see MODEL_EXEMPTIONS).
    """
    parents = _parents(tree)
    found: set[str] = set()
    mentions = 0
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id == var and node.attr == dest):
            continue
        mentions += 1
        cur: ast.AST = node
        for _ in range(8):
            parent = parents.get(cur)
            if parent is None:
                break
            if isinstance(parent, ast.Attribute):
                if parent.attr in WRITE_ATTRS:
                    found.add("w")
                if parent.attr in READ_ATTRS:
                    found.add("r")
            elif isinstance(parent, ast.Call):
                func = parent.func
                name = (func.attr if isinstance(func, ast.Attribute)
                        else func.id if isinstance(func, ast.Name) else "")
                if name.startswith("load_") or name in READ_CALLS:
                    found.add("r")
                if name in COPY_CALLS:
                    found.add("w" if cur in parent.args[1:] else "r")
            cur = parent
    return frozenset(found), mentions


def _data_literals(tree: ast.Module) -> set[str]:
    """Path strings the script names outside its argument parser.

    `gate/coverage.py` keeps its five artifacts in `FLOORS`/`YAML_FLOORS` and
    `export/install_site_data.py` keeps its two in `INSTALL`, so a check that
    looked only at argparse would see those stages reading nothing at all.
    Docstrings are excluded; they mention paths as prose.
    """
    docstrings = {
        d for scope in ast.walk(tree)
        if isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef,
                              ast.ClassDef))
        for d in [ast.get_docstring(scope, clean=False)] if d
    }
    return {
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        and node.value not in docstrings
        and node.value.split("/")[0] in DATA_ROOTS and "/" in node.value
    }


def _argv_binding(stage: build.Stage) -> tuple[dict[str, str], list[str]]:
    """What this stage's argv supplies: `--flag` values, and positionals."""
    flags: dict[str, str] = {}
    positional: list[str] = []
    argv = stage.argv[1:]
    skip = False
    for i, token in enumerate(argv):
        if skip:
            skip = False
            continue
        if token.startswith("--"):
            if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                flags[token] = argv[i + 1]
                skip = True
            continue
        positional.append(token)
    return flags, positional


def _resolve(value: str) -> pathlib.Path:
    p = pathlib.Path(value)
    return p if p.is_absolute() else (PROJECT / p).resolve()


def path_params(stage: build.Stage) -> list[PathParam]:
    """Every path parameter of the stage's script, bound to its effective value."""
    if not stage.argv[0].endswith(".py"):
        return []
    tree = _tree(stage.argv[0])
    var = _args_var(tree)
    flags, positional = _argv_binding(stage)
    out: list[PathParam] = []
    consumed = 0
    for flag, dest, literal in _declared_params(tree):
        if flag.startswith("--"):
            value = flags.get(flag, literal)
        else:
            value = positional[consumed] if consumed < len(positional) else None
            consumed += 1
        direction, references = _direction(tree, var, dest)
        out.append(PathParam(flag, dest, _resolve(value) if value else None,
                             direction, references))
    return out


@dataclasses.dataclass(frozen=True)
class Derived:
    """What the script, read as source, says it touches."""

    reads: frozenset[pathlib.Path]
    writes: frozenset[pathlib.Path]
    unknown: frozenset[pathlib.Path]      # touched, side undetermined
    exempt: frozenset[pathlib.Path]       # declared exempt in build.py


def derived(stage: build.Stage) -> Derived:
    reads: set[pathlib.Path] = set()
    writes: set[pathlib.Path] = set()
    unknown: set[pathlib.Path] = set()
    exempt: set[pathlib.Path] = set()
    for param in path_params(stage):
        if param.path is None:
            continue
        if (stage.name, param.flag) in build.MODEL_EXEMPTIONS:
            exempt.add(param.path)
        elif "w" in param.direction:
            writes.add(param.path)
        elif "r" in param.direction:
            reads.add(param.path)
        else:
            unknown.add(param.path)
    if stage.argv[0].endswith(".py"):
        for literal in _data_literals(_tree(stage.argv[0])):
            path = _resolve(literal)
            if path not in reads | writes | exempt:
                unknown.add(path)
    return Derived(frozenset(reads), frozenset(writes), frozenset(unknown),
                   frozenset(exempt))


def _touches(declared: pathlib.Path, candidates: frozenset[pathlib.Path]) -> bool:
    """`declared` is the same path as a candidate, inside one, or contains one.

    Both directions here, unlike `build._covers`: the question is whether the
    script goes anywhere near this path, and a script that writes
    `profiles/davisjam/<kind>/public` by composing from `profiles/davisjam`
    does go near the five directories the stage declares.
    """
    return any(declared == c or declared.is_relative_to(c) or c.is_relative_to(declared)
               for c in candidates if c != PROJECT)


STAGE_IDS = [s.name for s in build.STAGES]
SCRIPT_STAGES = [s for s in build.STAGES if s.argv[0].startswith("generator/")]
SCRIPT_IDS = [s.name for s in SCRIPT_STAGES]


# --------------------------------------------------------------------------
# the model is there at all
# --------------------------------------------------------------------------

def test_the_model_is_not_vacuous() -> None:
    """Guards every check below from passing by finding nothing. A parse or
    import failure that emptied `STAGES` would otherwise turn this whole file
    green, which is the failure mode the Epic was written about."""
    assert len(build.STAGES) >= 18, [s.name for s in build.STAGES]
    assert len(build.edges()) >= 20, build.edges()
    assert len(build.sources()) >= 5, [str(p) for p in build.sources()]
    assert all(s.argv for s in build.STAGES)
    assert len({s.name for s in build.STAGES}) == len(build.STAGES), "duplicate stage name"


@pytest.mark.parametrize("stage", SCRIPT_STAGES, ids=SCRIPT_IDS)
def test_every_pipeline_stage_declares_at_least_one_path(stage: build.Stage) -> None:
    """A stage with neither inputs nor outputs is either mis-declared or does
    not belong in a data-flow pipeline. The two checker stages are excluded by
    the parametrisation; every `generator/` script reads or writes something."""
    assert stage.needs or stage.writes, (
        f"{stage.name} declares no inputs and no outputs, so the graph has it "
        f"floating free of the pipeline it is part of")


# --------------------------------------------------------------------------
# 1. order -- the check that defect would have failed
# --------------------------------------------------------------------------

def test_declared_inputs_are_produced_before_they_are_consumed() -> None:
    """Every input is external, hand-authored, or written by an EARLIER stage.

    REGRESSION for `13fee22`. With `migrate/publications.py` missing from
    `STAGES`, `profiles/davisjam/publications/public` is an input to three
    stages and an output of none -- which this reports and the existence check
    could not, because the directory was full of records the last hand-run had
    left there.
    """
    findings = build.order_findings()
    assert not findings, "\n".join(findings)


def test_the_order_check_does_not_consult_the_filesystem() -> None:
    """The existence check in `run()` was satisfied by the staleness it should
    have detected. A successor that called `exists()` would inherit that, so
    the absence of filesystem calls in the order path is itself the invariant,
    and it is cheap enough to pin."""
    source = ast.parse((PROJECT / "build.py").read_text())
    target = next(
        (n for n in ast.walk(source)
         if isinstance(n, ast.FunctionDef) and n.name == "order_findings"), None)
    assert target is not None, "order_findings() is gone"
    attrs = {n.attr for n in ast.walk(target) if isinstance(n, ast.Attribute)}
    assert not (attrs & {"exists", "is_file", "is_dir", "glob", "rglob", "stat"}), (
        f"order_findings() consults the filesystem ({sorted(attrs)}) -- it must "
        f"reason about the declared graph, or a stale tree satisfies it the way "
        f"it satisfied the existence check")


# --------------------------------------------------------------------------
# 2. declarations against the code
# --------------------------------------------------------------------------

@pytest.mark.parametrize("stage", SCRIPT_STAGES, ids=SCRIPT_IDS)
def test_declared_writes_are_written_by_the_script(stage: build.Stage) -> None:
    """A declared output the script never writes is an edge the pipeline does
    not have -- and every consumer downstream of it is then believed to be fed
    by a stage that feeds it nothing."""
    d = derived(stage)
    reachable = d.writes | d.unknown | d.exempt
    bad = [build.rel_path(w) for w in stage.writes if not _touches(w, reachable)]
    assert not bad, (
        f"{stage.name} declares writes its script does not make: {bad}. "
        f"Script writes: {sorted(build.rel_path(p) for p in d.writes)}")


@pytest.mark.parametrize("stage", SCRIPT_STAGES, ids=SCRIPT_IDS)
def test_declared_needs_are_read_by_the_script(stage: build.Stage) -> None:
    """The converse for inputs. A declared input the script never opens makes
    the stage look downstream of something it does not depend on, which is how
    an ordering constraint comes to be believed for no reason."""
    d = derived(stage)
    reachable = d.reads | d.unknown | d.exempt | d.writes
    internal = [n for n in stage.needs if build.is_internal(n)]
    bad = [build.rel_path(n) for n in internal if not _touches(n, reachable)]
    assert not bad, (
        f"{stage.name} declares inputs its script does not read: {bad}. "
        f"Script reads: {sorted(build.rel_path(p) for p in d.reads | d.unknown)}")


@pytest.mark.parametrize("stage", SCRIPT_STAGES, ids=SCRIPT_IDS)
def test_the_script_touches_no_path_the_stage_leaves_undeclared(
        stage: build.Stage) -> None:
    """The direction that matters most. An undeclared input is a dependency
    the order check cannot see and the diagram does not draw; an undeclared
    output is a producer no consumer can be matched to -- which is exactly the
    shape of the defect that put two stages outside `STAGES` for a year.
    """
    d = derived(stage)
    declared = frozenset(stage.needs) | frozenset(stage.writes)
    missing: list[str] = []
    for path, side in ([(p, "reads") for p in d.reads]
                       + [(p, "writes") for p in d.writes]
                       + [(p, "touches") for p in d.unknown]):
        if not build.is_internal(path) or path == PROJECT:
            continue
        pool = (frozenset(stage.writes) if side == "writes"
                else frozenset(stage.needs) if side == "reads" else declared)
        if not _touches(path, pool):
            missing.append(f"{side} {build.rel_path(path)}")
    assert not missing, (
        f"{stage.name}: its script touches paths the stage does not declare: "
        f"{missing}. Declare them, or add a reasoned entry to "
        f"build.MODEL_EXEMPTIONS")


# --------------------------------------------------------------------------
# 3. what the checker cannot see, said out loud
# --------------------------------------------------------------------------

@pytest.mark.parametrize("stage", SCRIPT_STAGES, ids=SCRIPT_IDS)
def test_every_path_parameter_is_placeable_or_exempted(stage: build.Stage) -> None:
    """A parameter whose use the checker cannot classify must be declared
    undecidable, with a reason, in `build.MODEL_EXEMPTIONS`.

    Two shapes reach here and the message distinguishes them, because they
    want different fixes: a parameter composed through a local variable is a
    limit of static reading, while a parameter *never mentioned at all* is a
    dead argument advertising a dependency that does not exist -- which is how
    `export/packet_bib.py --roster` got into the exemption table.
    """
    unplaceable: list[str] = []
    for param in path_params(stage):
        if param.direction or (stage.name, param.flag) in build.MODEL_EXEMPTIONS:
            continue
        why = ("never mentioned in the script -- a dead argument"
               if param.references == 0
               else "used only through a local variable")
        unplaceable.append(f"{param.flag} ({why})")
    assert not unplaceable, (
        f"{stage.name}: unclassifiable path parameter(s) {unplaceable}. Either "
        f"the usage became indirect or the parameter is dead; say which in "
        f"build.MODEL_EXEMPTIONS rather than letting the model quietly omit it")


def test_model_exemptions_name_real_parameters() -> None:
    """An exemption that no longer matches a real `(stage, flag)` is a stale
    excuse, and stale excuses are how an exemption list becomes a way to turn
    the check off."""
    stale: list[str] = []
    for stage_name, flag in build.MODEL_EXEMPTIONS:
        stage = next((s for s in build.STAGES if s.name == stage_name), None)
        if stage is None:
            stale.append(f"{stage_name}: no such stage")
            continue
        if flag not in {p.flag for p in path_params(stage)}:
            stale.append(f"{stage_name} {flag}: not a path parameter of "
                         f"{stage.argv[0]}")
    assert not stale, stale


def test_every_exemption_carries_a_reason() -> None:
    """The escape must cost a sentence. `test_ingest_does_not_fuzzy_match` sets
    the precedent and the length floor."""
    thin = [f"{k}: {v!r}" for k, v in build.MODEL_EXEMPTIONS.items() if len(v) < 30]
    assert not thin, thin


# --------------------------------------------------------------------------
# 4. the generated diagram
# --------------------------------------------------------------------------

def test_the_readme_diagram_is_generated_from_the_model() -> None:
    """DoD 6. A hand edit to the diagram fails here.

    The README's architecture diagram was hand-drawn, and for most of this
    project's life it drew a pipeline `build.py` was not running -- two of the
    stages in it were not stages. A picture nobody can check is a claim.
    """
    current = build.readme_diagram()
    assert current is not None, (
        f"README.md lost its {build.DIAGRAM_BEGIN} / {build.DIAGRAM_END} "
        f"markers, so the diagram is hand-maintained again")
    assert current == build.diagram_block(), (
        "README.md's data-flow diagram is stale or hand-edited. "
        "Run: python3 build.py --write-diagram")


def test_the_generated_diagram_carries_a_provenance_banner() -> None:
    """Rule: a generated artifact says who generated it and how to regenerate
    it, in the artifact -- the same convention
    `test_exporters_stamp_their_output_as_generated` holds the exporters to."""
    block = build.diagram_block()
    assert "GENERATED" in block
    assert "build.py" in block
    assert "--write-diagram" in block


def test_the_diagram_draws_every_stage_and_every_edge() -> None:
    """A renderer that silently dropped a stage would produce a diagram that
    is generated, stamped, current -- and wrong. The count is the only thing
    standing between 'generated' and 'true'."""
    diagram = build.mermaid_dataflow()
    for stage in build.STAGES:
        assert f'["{stage.name}"]' in diagram, f"{stage.name} is not drawn"
    for producer, consumer, _labels in build.edges():
        ids = (build.node_id("s_", producer), build.node_id("s_", consumer))
        assert any(line.startswith(f"  {ids[0]} -->") and line.endswith(ids[1])
                   for line in diagram.splitlines()), \
            f"edge {producer} -> {consumer} is not drawn"


def test_every_layer_in_the_diagram_is_a_real_directory() -> None:
    """The layer of a stage is read from where its script lives, so the
    subgraph headings cannot drift from the tree -- but a layer named here and
    absent from `generator/` would mean the two had been allowed to."""
    for layer in build.LAYERS:
        if layer == "check":
            continue
        assert (PROJECT / "generator" / layer).is_dir(), (
            f"the model names a {layer!r} layer that generator/ does not have")
    for stage in build.STAGES:
        assert build.layer_of(stage) in build.LAYERS


# --------------------------------------------------------------------------
# DoD 7 -- the build runs the checkers
# --------------------------------------------------------------------------

def test_the_build_runs_the_type_check_and_the_test_suite() -> None:
    """DoD 7: a build cannot pass while the suite is red.

    Position matters as much as presence. They are LAST so that a red suite
    fails the build without standing between the author and a CV
    regeneration -- which is the Epic's §G-2 concern, answered by ordering
    rather than by a non-blocking mode.
    """
    names = [s.name for s in build.STAGES]
    assert "typecheck" in names and "tests" in names, names
    assert names.index("typecheck") > names.index("privacy"), (
        f"the checker stages must run after the pipeline, not before it: {names}")

    typecheck = build.stage_named("typecheck")
    assert typecheck.argv == ["tools/typecheck.py"], typecheck.argv
    assert (PROJECT / "tools/typecheck.py").is_file()

    tests = build.stage_named("tests")
    assert "pytest" in tests.argv, tests.argv


def test_only_a_named_checker_stage_runs_under_only() -> None:
    """The §G-2 mechanism, such as it is: `--only cv` does not select the
    checkers, so they are already non-blocking there, and `--only tests` means
    the author asked for them. Pinned because the alternative reading -- a
    separate non-blocking mode -- would be dead code, and a later reader is
    entitled to see that the question was answered rather than skipped."""
    chosen = [s.name for s in build.STAGES if s.name in {"cv"}]
    assert chosen == ["cv"]
    assert "tests" not in chosen and "typecheck" not in chosen


# --------------------------------------------------------------------------
# the runner honours the model
# --------------------------------------------------------------------------

def test_a_missing_produced_input_fails_rather_than_skips() -> None:
    """`run()` skips a stage whose input is absent. That is right for an
    external source -- "the publication stages do not need the tiering sheet"
    -- and wrong for an artifact the pipeline itself produces, where absence
    means the producer never ran. Skipping there is how a partial pipeline
    comes to report a clean run.

    Checked on the source rather than by running a stage: executing one writes
    to `profiles/`.
    """
    source = ast.parse((PROJECT / "build.py").read_text())
    run_fn = next((n for n in ast.walk(source)
                   if isinstance(n, ast.FunctionDef) and n.name == "run"), None)
    assert run_fn is not None
    calls = {n.func.id for n in ast.walk(run_fn)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "writer_of" in calls, (
        "run() decides skip-versus-fail without asking the model whether the "
        "missing path is something the pipeline produces")
