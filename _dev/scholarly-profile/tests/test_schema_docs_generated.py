"""`schema/*.md` is generated from the types, and this is what says so.

The record model's enforcement rung is CODEGEN: `generator/_schema.py` is the
source and `schema/` is output. A rung only holds if something fails when the
output stops matching the source, so these tests regenerate into a temp
directory and compare byte-for-byte. A hand-edit to a generated file fails
here, and so does a type change whose author forgot to re-run the emitter --
which is the case that actually matters, because `schema/publication.md` spent
its whole life as a hand-maintained fourth copy of facts the types already
declared and nothing could tell a reader it had gone stale.

The comparison is against a FRESH WRITE rather than against `render_all()` in
memory, so the writer is covered too: a renderer that is right and a writer
that drops a file would otherwise pass.
"""

from __future__ import annotations

import pathlib
import typing

import pytest

import _schema
from conftest import PROJECT

from tools import gen_schema_docs

SCHEMA_DIR = PROJECT / "schema"


@pytest.fixture(scope="module")
def regenerated(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    """What the emitter writes right now, read back off disk."""
    dest = tmp_path_factory.mktemp("schema")
    gen_schema_docs.write_all(dest)
    return {p.name: p.read_text() for p in dest.glob("*.md")}


def test_the_emitter_produces_files_at_all(regenerated: dict[str, str]) -> None:
    """Guards every test below from passing vacuously on an emitter that
    silently produced nothing."""
    assert len(regenerated) >= 10, sorted(regenerated)
    assert "publication.md" in regenerated, sorted(regenerated)


def _emitted_names() -> list[str]:
    return sorted(gen_schema_docs.render_all())


@pytest.mark.parametrize("name", _emitted_names())
def test_schema_doc_is_current(name: str, regenerated: dict[str, str]) -> None:
    """A generated file that differs from the types is the exact failure this
    Epic's record-model rung exists to prevent."""
    path = SCHEMA_DIR / name
    assert path.is_file(), (
        f"schema/{name} is missing -- run `python3 tools/gen_schema_docs.py`")
    assert path.read_text() == regenerated[name], (
        f"schema/{name} does not match the types in generator/_schema.py. "
        f"Either it was hand-edited, or a type changed and the emitter was not "
        f"re-run: `python3 tools/gen_schema_docs.py`")


def test_schema_dir_holds_nothing_the_emitter_does_not_write() -> None:
    """A file left behind when a type is renamed is stale in the one way a
    per-file comparison cannot see: there is no longer anything to compare it
    against, so it sits in `schema/` describing a shape that no longer exists
    and reads exactly like the current ones."""
    emitted = set(gen_schema_docs.render_all())
    leftover = sorted({p.name for p in SCHEMA_DIR.glob("*.md")} - emitted)
    assert not leftover, (
        f"schema/ holds {leftover}, which the emitter does not write -- a type "
        f"was renamed or removed and its document outlived it")


def test_every_generated_file_says_it_is_generated() -> None:
    """The convention `tests/test_architecture_lint.py` enforces on the
    exporters, applied to this emitter's own output: a hand-edit should be a
    mistake someone can SEE, not one they discover when the next run discards
    it."""
    for path in sorted(SCHEMA_DIR.glob("*.md")):
        head = "".join(path.read_text().splitlines(keepends=True)[:5])
        assert "GENERATED" in head, f"{path.name} carries no GENERATED banner"
        assert "tools/gen_schema_docs.py" in head, (
            f"{path.name}'s banner does not name its emitter, so a reader who "
            f"wants to change it has nowhere to go")


def test_every_record_shape_is_documented_somewhere() -> None:
    """The coverage join: a new TypedDict in `_schema.py` must show up in some
    emitted file, as a root or nested inside one.

    Without this the emitter could quietly stop covering a shape -- the root
    rule is derived from the loaders and the reference graph, so adding a type
    that no loader returns and nothing references is the easy mistake, and its
    file would simply never be written.
    """
    rendered = gen_schema_docs.render_all()
    corpus = "\n".join(rendered.values())
    undocumented: list[str] = []
    for name in sorted(gen_schema_docs.typed_dicts()):
        if f"`{name}`" not in corpus:
            undocumented.append(name)
    assert not undocumented, (
        f"generator/_schema.py declares {undocumented}, which appears in no "
        f"file under schema/ -- the shape exists and nothing describes it")


def test_required_names_a_documented_record_kind() -> None:
    """`REQUIRED`'s keys are strings and the emitter joins them to root types by
    snake-casing the type name. A kind that matches no root would silently lose
    its `required` column, so the emitter raises instead -- this pins that it
    does."""
    assert set(_schema.REQUIRED) == {"publication", "grant", "person", "venue"}
    rendered = gen_schema_docs.render_all()
    for kind, fields in _schema.REQUIRED.items():
        text = rendered[f"{kind}.md"]
        for field in fields:
            assert f"| `{field}` |" in text, (
                f"schema/{kind}.md does not list {field!r}, which "
                f"REQUIRED[{kind!r}] claims every record carries")


def test_the_emitter_reads_the_types_not_a_hand_kept_list() -> None:
    """The root set must be DERIVED, or the emitter is itself a fourth copy.

    Pinned structurally rather than by eyeballing the source: every root is
    either a `load_*` return shape or a type nothing else references, and the
    two sets together are exactly what gets a file.
    """
    tds = gen_schema_docs.typed_dicts()
    renderer = gen_schema_docs.Renderer(gen_schema_docs.literal_aliases())
    referenced = gen_schema_docs.referenced_names(renderer, tds)
    loader_roots = set(gen_schema_docs.loader_root_types())
    expected = loader_roots | (set(tds) - referenced)

    assert set(gen_schema_docs.root_types()) == expected
    files = set(gen_schema_docs.render_all()) - {"index.md"}
    assert {gen_schema_docs.doc_filename(n) for n in expected} == files

    # The loaders really are the primary source -- if this ever drops to zero
    # the root set has quietly become "whatever nothing references", which is a
    # weaker rule than the one the emitter documents.
    assert loader_roots, "no load_* function in _schema.py declares its return type"
    assert "Publication" in loader_roots
    assert typing.is_typeddict(tds["Publication"])


def test_schema_docs_are_in_the_repo_and_not_only_in_the_check() -> None:
    """`--check` passing against an empty directory would be vacuous. The files
    have to be committed, because their whole purpose is to be READ."""
    assert SCHEMA_DIR.is_dir()
    found = sorted(p.name for p in SCHEMA_DIR.glob("*.md"))
    assert len(found) >= 10, found
    assert "index.md" in found, found


def test_check_mode_reports_clean_on_the_committed_tree() -> None:
    """The CLI's own `--check` path, exercised rather than assumed -- it is what
    a build stage would call, and a `--check` that cannot fail is a report."""
    assert gen_schema_docs.main(["--check", "--out", str(SCHEMA_DIR)]) == 0


def test_check_mode_fails_on_a_hand_edit(tmp_path: pathlib.Path) -> None:
    """The injection case, as a test rather than as a memory: seed the defect
    the check exists to catch and assert it fails. Done against a copy so the
    real tree is never mutated."""
    gen_schema_docs.write_all(tmp_path)
    assert gen_schema_docs.main(["--check", "--out", str(tmp_path)]) == 0

    edited = tmp_path / "publication.md"
    edited.write_text(edited.read_text().replace("`RecordKey`", "`str`"))
    assert gen_schema_docs.main(["--check", "--out", str(tmp_path)]) == 1

    # And the other shape of staleness: a document for a type that no longer
    # exists, which no per-file comparison can see.
    gen_schema_docs.write_all(tmp_path)
    (tmp_path / "retired_shape.md").write_text("# `RetiredShape`\n")
    assert gen_schema_docs.main(["--check", "--out", str(tmp_path)]) == 1


def test_check_mode_fails_on_a_missing_file(tmp_path: pathlib.Path) -> None:
    """The stale-by-absence case: someone adds a record type and commits the
    types without the document."""
    gen_schema_docs.write_all(tmp_path)
    (tmp_path / "venue.md").unlink()
    assert gen_schema_docs.main(["--check", "--out", str(tmp_path)]) == 1
