"""Seed the defect each gate exists to catch, and assert the gate FAILS.

A gate nobody tests is a claim, not a control. Every one of these four was
wrong on first write and only deliberately breaking it found out; the worst
case is on record in the Epic's §1 table -- the confidentiality gate's taint
regex was missing `re.S`, so it PASSED a tree containing a deliberate leak.
That is strictly worse than having no gate, because the tree then looks clean.

Two things learned the hard way shape every test below.

**An invalid injection is worse than none.** The first attempt to
injection-test `coverage.py` deleted a record file under
`profiles/.../publications/public/`, and the gate passed -- because the gate
reads `build/cv-records.json`, which the deletion did not touch. The gate was
fine; the test was wrong, and a test like that converts "unchecked" into
"checked and fine". So each group below starts by naming what its gate
actually MEASURES, and the injection is aimed there:

    coverage.py           build/cv-{records,activities,grants}.json and two
                          profiles/**/public/*.yaml -- NOT the record tree
    no_private_tracked.py `git ls-files` + `git diff --cached` for check 1-2;
                          for check 3, private YAML carrying
                          `disclosure: private` against every non-private file
    cv_render_gate.py     a captured baseline's text / page images, versus a
                          fresh compile of the candidate `.tex`
    site_render_gate.py   a captured JSON snapshot of every `.md` carrying a
                          GENERATED banner, versus the live pages

**Records are DERIVED.** An injection the next pipeline run silently repairs
is not an injection. Everything here is seeded into a throwaway copy
(`tmp_path`) of the measured input, never into the live tree -- so no test can
leave a real leak behind, and `git status --porcelain profiles/` stays empty
by construction rather than by cleanup.

The two render gates are covered at their COMPARISON LOGIC, not their
compilation: `cv_render_gate.compare` is driven with `compile_tex` /
`normalized_text` / `page_images` stubbed, because a real `latexmk` run is
minutes and this suite is seconds. What that leaves unexercised is named in
the group's own docstring rather than implied by a green badge.
"""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
from typing import Any

import pytest
import yaml

from conftest import PROJECT

import coverage as coverage_gate
import cv_render_gate
import no_private_tracked
import site_render_gate


def test_the_module_under_test_is_the_gate_and_not_the_pypi_package() -> None:
    """`generator/gate/coverage.py` shares a name with `coverage` on PyPI.

    `tests/conftest.py` puts the gate directory first on `sys.path`, so the
    bare import resolves to the gate -- but a plugin that imports `coverage`
    before conftest runs (`pytest --cov`) would win the `sys.modules` race and
    every assertion below would then be made about the wrong module, quietly.
    This is the one check that cannot be allowed to be implicit.
    """
    assert pathlib.Path(coverage_gate.__file__) == PROJECT / "generator" / "gate" / "coverage.py", (
        f"`import coverage` resolved to {coverage_gate.__file__} -- that is the "
        f"PyPI package, not the gate; the tests below are testing nothing")


def _assert_refused(code: int, out: str, *, names: str) -> None:
    """The gate must FAIL, and its message must name what broke."""
    assert code == 1, f"the gate PASSED a tree with the defect seeded:\n{out}"
    assert names in out, f"the gate failed but did not name {names!r}:\n{out}"


# --------------------------------------------------------------------------
# coverage.py
#
# MEASURES: row counts and per-field coverage over three `build/*.json`
# artifacts, plus the size of two mappings in `profiles/**/public/*.yaml`.
# Twelve floors over five files; the `--root` flag relocates all five, which
# is what makes a throwaway copy a faithful subject.
#
# Twelve floors, seven distinct SHAPES. Grouped by the branch of `count()`
# each one takes, because that is what can independently be wrong:
#
#   len                 3 floors (records/activities/grants) -- one branch,
#                       `len(docs)`; one injection covers all three
#   authors             1 floor  -- sums list LENGTHS, with `str` excluded;
#                       its own branch, and the exclusion is load-bearing
#   truthy field        5 floors (year, venue, acceptance_rate, number,
#                       my_share_usd) -- one branch, `if d.get(field)`;
#                       one injection covers all five
#   supervision_subsec  1 floor  -- a conjunction over two fields
#   YAML mapping size   2 floors (venues, people) -- a separate loop entirely
#   MISSING input       any floor whose file is absent
#   dead floor          `unknown_floor_fields()` -- the gate's own failure mode
# --------------------------------------------------------------------------

MEASURED_JSON = ("build/cv-records.json", "build/cv-activities.json",
                 "build/cv-grants.json")
MEASURED_YAML = ("profiles/davisjam/venues/public/registry.yaml",
                 "profiles/davisjam/people/public/roster.yaml")


@pytest.fixture
def coverage_root(tmp_path: pathlib.Path) -> pathlib.Path:
    """A throwaway root holding exactly the five files the gate reads."""
    for rel in MEASURED_JSON + MEASURED_YAML:
        src = PROJECT / rel
        assert src.is_file(), (
            f"{rel} is absent -- run the pipeline before aiming an injection "
            f"at it; a MISSING finding would mask every other one")
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return tmp_path


def _run_coverage(root: pathlib.Path,
                  capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = coverage_gate.main(["--root", str(root)])
    return code, capsys.readouterr().out


def _rows(root: pathlib.Path, rel: str) -> list[dict[str, object]]:
    """The artifact's rows, read through the gate's OWN loader then widened.

    Read via `coverage_gate.LOADERS` so an injection cannot be aimed at a file
    the gate does not in fact read -- the mistake this whole file exists to
    stop. Widened with `dict(row)` per C-7, because a floor names its field as
    a string and an injection that removes one must name it the same way.
    """
    return [dict(r) for r in coverage_gate.LOADERS[rel](root / rel)]


def _write_rows(root: pathlib.Path, rel: str, rows: list[dict[str, object]]) -> None:
    (root / rel).write_text(json.dumps(rows, indent=1))


def test_coverage_gate_passes_the_five_files_it_measures_and_nothing_else(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The negative control, and the statement of scope.

    The fixture copies five files and no record directory whatsoever, and the
    gate is green. That is the lesson of the failed first injection made
    mechanical: deleting a record under `profiles/**/publications/public/`
    cannot move a single floor, because no floor reads it.
    """
    code, out = _run_coverage(coverage_root, capsys)
    assert code == 0, f"a faithful copy of the measured inputs did not pass:\n{out}"
    assert "PASS -- 12 coverage floor(s) held" in out


def test_coverage_gate_fails_when_rows_are_dropped(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`len` branch. Floor 139; 146 rows become 138."""
    rows = _rows(coverage_root, "build/cv-records.json")
    assert len(rows) > 139
    _write_rows(coverage_root, "build/cv-records.json", rows[:138])
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out, names="publication records fell to 138, floor is 139")


def test_coverage_gate_fails_when_a_field_empties_while_the_row_count_holds(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Truthy-field branch -- the §1 defect shape exactly.

    The row count never moves; ten records lose their year. This is the pair
    of defects the gate's docstring opens with (a fix for the venue parse
    regressed the year fallback, 129 -> 103, and both runs reported success).
    """
    rows = _rows(coverage_root, "build/cv-records.json")
    # Both numbers are LOOKED UP, not pinned. This read "fell to 128, floor is
    # 129" until retiring one record moved the count to 127, and the test then
    # failed for a reason that had nothing to do with the gate. The count comes
    # from the fixture and the floor from the gate's own FLOORS table, so
    # neither is a snapshot this file has to keep in step by hand.
    before = sum(1 for r in rows if r.get("year"))
    floor = next(f for path, label, _field, f in coverage_gate.FLOORS
                 if path == "build/cv-records.json"
                 and label == "records with a year")
    dropped = 0
    for row in rows:
        if dropped == 10:
            break
        if row.pop("year", None):
            dropped += 1
    assert dropped == 10
    _write_rows(coverage_root, "build/cv-records.json", rows)
    code, out = _run_coverage(coverage_root, capsys)
    assert f"publication records               {len(rows):7d}" not in out  # count held
    _assert_refused(code, out,
                    names=f"records with a year fell to {before - dropped}, "
                          f"floor is {floor}")


def test_coverage_gate_does_not_count_an_author_list_that_became_a_string(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`authors` branch, and its load-bearing `str` exclusion.

    Every record's author list is replaced by a 40-character STRING. A counter
    that merely asked for `len()` would report 146 x 40 = 5840 slots, sail past
    the floor of 752, and call a CV with no authors on it a clean run. The
    gate must report zero.
    """
    rows = _rows(coverage_root, "build/cv-records.json")
    for row in rows:
        row["authors"] = "Davis, J. and a plausible looking string"
    _write_rows(coverage_root, "build/cv-records.json", rows)
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out, names="author slots fell to 0, floor is 752")


def test_coverage_gate_fails_when_a_supervision_record_loses_its_subsection(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The conjunction branch, first conjunct removed.

    The subsection is the only thing distinguishing an advisee from a
    committee membership; losing it once put another advisor's thesis on
    James's page. The floor sits exactly at 30, so one record is enough.
    """
    rows = _rows(coverage_root, "build/cv-activities.json")
    victim = next(r for r in rows if r.get("kind") == "CurrentThesisSupervision"
                  and r.get("subsection"))
    victim.pop("subsection")
    _write_rows(coverage_root, "build/cv-activities.json", rows)
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out,
                    names="supervision records with a subsection fell to 29, floor is 30")


def test_coverage_gate_fails_when_a_supervision_record_loses_its_kind(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The same floor, second conjunct. A supervision entry reclassified as
    mentoring keeps its subsection and still stops being supervised -- the
    row count across the file does not move at all."""
    rows = _rows(coverage_root, "build/cv-activities.json")
    victim = next(r for r in rows if r.get("kind") == "CurrentThesisSupervision"
                  and r.get("subsection"))
    victim["kind"] = "ShortMentoringEntry"
    _write_rows(coverage_root, "build/cv-activities.json", rows)
    code, out = _run_coverage(coverage_root, capsys)
    assert "activity records                     150" in out, (
        f"the file should still hold 150 rows:\n{out}")
    _assert_refused(code, out,
                    names="supervision records with a subsection fell to 29, floor is 30")


def test_coverage_gate_fails_when_a_yaml_registry_shrinks(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The YAML loop -- a separate code path reading a MAPPING's size, not rows."""
    rel = "profiles/davisjam/venues/public/registry.yaml"
    # Deliberately schemaless at this surface (type-system-design §2): the
    # injection needs the raw mapping the gate's own `load_mapping` returns.
    doc: dict[str, Any] = coverage_gate.load_mapping(coverage_root / rel)
    venues: dict[str, Any] = doc["venues"]
    assert len(venues) > 55
    doc["venues"] = dict(list(venues.items())[:54])
    (coverage_root / rel).write_text(yaml.safe_dump(doc))
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out, names="venues fell to 54, floor is 55")


def test_coverage_gate_fails_when_a_measured_artifact_is_absent(
        coverage_root: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A stale or unrun pipeline must not read as a held floor.

    This is the other half of the §R finding: for publications the pipeline
    was not running at all, and a gate whose input is missing has to say so
    rather than count whatever is left.
    """
    (coverage_root / "build/cv-grants.json").unlink()
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out, names="MISSING  build/cv-grants.json")


def test_coverage_gate_reports_a_floor_whose_field_no_type_declares(
        monkeypatch: pytest.MonkeyPatch, coverage_root: pathlib.Path,
        capsys: pytest.CaptureFixture[str]) -> None:
    """The gate's OWN failure mode: a dead floor.

    A floor names its field as a string. Add one nothing declares -- the shape
    a typo in the FLOORS table takes -- and the floor would otherwise count 0
    of something forever while reporting a clean run.
    """
    monkeypatch.setattr(coverage_gate, "FLOORS", coverage_gate.FLOORS + [
        ("build/cv-records.json", "records with a doi", "doi", 1)])
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out, names="floor 'records with a doi' reads field 'doi'")


def test_coverage_gate_reports_a_floor_whose_producer_renamed_its_field(
        monkeypatch: pytest.MonkeyPatch, coverage_root: pathlib.Path,
        capsys: pytest.CaptureFixture[str]) -> None:
    """The same check from the other side, and the one the docstring names:
    rename `venue` in `ingest/cv_source.py` and every row answers `None`, so
    the floor counts 0 and nothing says why. Simulated by dropping the field
    from the declared shape, since that is the join the check actually makes.
    """
    shapes = dict(coverage_gate.SHAPES)
    shapes["build/cv-records.json"] = frozenset(
        shapes["build/cv-records.json"] - {"venue"})
    monkeypatch.setattr(coverage_gate, "SHAPES", shapes)
    code, out = _run_coverage(coverage_root, capsys)
    _assert_refused(code, out, names="floor 'records with a venue' reads field 'venue'")


# --------------------------------------------------------------------------
# no_private_tracked.py
#
# MEASURES, check 1 and 2: the paths `git ls-files -- <root>` and
# `git diff --cached --name-only -- <root>` report. Not the working tree --
# an untracked private file is not a finding, which is the point.
# MEASURES, check 3: every `*.yaml` under a `private/` directory that carries
# `disclosure: private`, reduced to {scheme name: {venue: tier}}, searched for
# in every non-private file under `--profiles` and `--artifacts`.
#
# One fixture tree per LEAK SHAPE, per Epic §2 Phase 5. The live `profiles/`
# tree is read but never written.
# --------------------------------------------------------------------------

ROOT = "_dev/scholarly-profile"


def _git(repo: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, text=True, timeout=120)


@pytest.fixture
def repo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A git repo mirroring the policed path prefix, with one public file."""
    _git(tmp_path, "init", "-q", ".")
    _git(tmp_path, "config", "user.email", "t@example.invalid")
    _git(tmp_path, "config", "user.name", "injection test")
    public = tmp_path / ROOT / "profiles" / "davisjam" / "venues" / "public"
    public.mkdir(parents=True)
    (public / "registry.yaml").write_text("venues:\n  ICSE:\n    full_name: ICSE\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "public only")
    return tmp_path


def _track(repo: pathlib.Path, rel: str, body: str = "x: 1\n") -> None:
    p = repo / ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)
    # `-f` because the real repo's `.gitignore` is exactly what this check
    # exists not to trust: `git add -f` walks straight through it.
    _git(repo, "add", "-f", "--", str(p))


def test_a_tree_with_no_private_path_tracked_is_not_a_finding(
        repo: pathlib.Path) -> None:
    """Negative control. A gate that always fires is as useless as one that
    never does, and both pass an injection test that only seeds defects."""
    assert no_private_tracked.check_tracked(repo, ROOT) == []


def test_a_tracked_private_record_is_refused(repo: pathlib.Path) -> None:
    """Leak shape 1 -- the path check. A private record inside the tree,
    committed, which `.gitignore` did not stop."""
    _track(repo, "profiles/davisjam/venues/private/purdue.yaml")
    _git(repo, "commit", "-qm", "oops")
    findings = no_private_tracked.check_tracked(repo, ROOT)
    assert findings == ["TRACKED PRIVATE RECORD: "
                        f"{ROOT}/profiles/davisjam/venues/private/purdue.yaml"], findings


def test_a_tracked_private_derived_artifact_is_refused(repo: pathlib.Path) -> None:
    """Leak shape 2 -- confidential by PROVENANCE, not by path. A packet built
    with `--include-private` sits outside any `private/` directory, so the
    path rule above cannot see it; both of its spellings are named here."""
    _track(repo, "build-private/packet.pdf", body="%PDF\n")
    _track(repo, "cv.private.pdf", body="%PDF\n")
    _git(repo, "commit", "-qm", "oops")
    findings = no_private_tracked.check_tracked(repo, ROOT)
    assert sorted(findings) == sorted([
        f"TRACKED PRIVATE-DERIVED ARTIFACT: {ROOT}/build-private/packet.pdf",
        f"TRACKED PRIVATE-DERIVED ARTIFACT: {ROOT}/cv.private.pdf"]), findings


def test_a_private_path_that_is_only_STAGED_is_refused(repo: pathlib.Path) -> None:
    """Leak shape 3 -- the point is to fire BEFORE the commit. Staged and not
    committed, so `git diff --cached` carries it and the gate must too."""
    _track(repo, "profiles/davisjam/venues/private/purdue.yaml")
    findings = no_private_tracked.check_tracked(repo, ROOT)
    assert any(f.startswith("STAGED PRIVATE PATH:") for f in findings), findings


def test_an_untracked_private_file_is_deliberately_not_a_finding(
        repo: pathlib.Path) -> None:
    """The boundary of checks 1-2, stated so it cannot be mistaken for a gap.
    The private records are SUPPOSED to exist on disk; only tracking them is
    the offence, and the taint check is what covers their contents."""
    p = repo / ROOT / "profiles/davisjam/venues/private/purdue.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("scheme: purdue\ndisclosure: private\n")
    assert no_private_tracked.check_tracked(repo, ROOT) == []


def _private_scheme(tmp_path: pathlib.Path) -> pathlib.Path:
    """A minimal stand-in for `venues/private/purdue.yaml`.

    Two venues at distinct tiers. Deliberately schemaless at this surface
    (type-system-design §2): these documents share a filename pattern and
    nothing else.
    """
    d = tmp_path / "profiles" / "davisjam" / "venues" / "private"
    d.mkdir(parents=True)
    p = d / "purdue.yaml"
    p.write_text(
        "scheme: purdue\n"
        "disclosure: private\n"
        "venues:\n"
        "- abbreviation: ICSE\n"
        "  full_name: International Conference on Software Engineering\n"
        "  tier: 1\n"
        "- abbreviation: SANER\n"
        "  full_name: Software Analysis Evolution and Reengineering\n"
        "  tier: 3\n")
    return p


def test_taint_fires_when_a_public_file_names_the_private_scheme_as_a_field(
        tmp_path: pathlib.Path) -> None:
    """Leak shape 4 -- the scheme NAME used as a field.

    Not as a word: the gate's own comment says matching text flagged the CV,
    because the scheme is named after the institution and "Purdue:" appears
    throughout a Purdue CV. Only a structured file can carry a FIELD, and
    `_has_key` walks for one at any depth -- so the fixture buries it.
    """
    private = _private_scheme(tmp_path)
    public = tmp_path / "registry.yaml"
    public.write_text("venues:\n  ICSE:\n    tiers:\n      purdue: 1\n")
    findings = no_private_tracked.check_taint([private], [public])
    assert any("names the private scheme 'purdue' as a field" in f
               for f in findings), findings


def test_taint_fires_when_a_venue_and_its_private_tier_sit_on_separate_lines(
        tmp_path: pathlib.Path) -> None:
    """Leak shape 5 -- the ASSOCIATION, and the regression test for the §1 row.

    `taint regex missing re.S | gate PASSED | tree contained a deliberate
    leak`. In YAML the venue and its tier are ALWAYS on separate lines, so
    without `re.S` the `.` stopped at the newline and this check silently
    caught nothing at all. The fixture below is only a leak across a newline;
    if that stops being a finding, the gate has gone blind again.
    """
    private = _private_scheme(tmp_path)
    public = tmp_path / "leaked.yaml"
    public.write_text("venues:\n- abbreviation: SANER\n  tier: 3\n")
    findings = no_private_tracked.check_taint([private], [public])
    assert any("pairs 'SANER' with its purdue tier 3" in f for f in findings), findings


def test_taint_fires_on_a_pairing_in_prose_not_only_in_structured_data(
        tmp_path: pathlib.Path) -> None:
    """Leak shape 6 -- the same association retyped into a generated page.
    The scheme-as-a-field check is restricted to yaml/json; the pairing check
    reads every public file as text, which is what covers a markdown page."""
    private = _private_scheme(tmp_path)
    public = tmp_path / "venues.md"
    public.write_text("ICSE is, internally, a tier 1 venue.\n")
    findings = no_private_tracked.check_taint([private], [public])
    assert any("pairs 'ICSE' with its purdue tier 1" in f for f in findings), findings


def test_taint_does_not_fire_on_a_venue_name_alone(tmp_path: pathlib.Path) -> None:
    """The negative the gate was rewritten FOR. Its first version compared
    tokens and produced 275 findings, all false, because a list of 1,766 venue
    names covering all of computer science has the vocabulary of every paper
    title. A public file may name a venue; what it may not do is tier it."""
    private = _private_scheme(tmp_path)
    public = tmp_path / "publications.md"
    public.write_text("Published at ICSE and at SANER, with an ICSE keynote.\n")
    assert no_private_tracked.check_taint([private], [public]) == []


def test_taint_ignores_a_private_file_that_does_not_declare_itself_private(
        tmp_path: pathlib.Path) -> None:
    """`disclosure: private` is the opt-in, so a sibling under `private/`
    without it contributes no scheme. Pinned because the live tree has exactly
    such a file (`venue_aliases.yaml`), and because a check that silently
    stops reading its input is this gate's recorded failure mode."""
    d = tmp_path / "profiles" / "davisjam" / "venues" / "private"
    d.mkdir(parents=True)
    undeclared = d / "venue_aliases.yaml"
    undeclared.write_text("scheme: purdue\nvenues:\n- abbreviation: SANER\n  tier: 3\n")
    public = tmp_path / "leaked.yaml"
    public.write_text("venues:\n- abbreviation: SANER\n  tier: 3\n")
    assert no_private_tracked.check_taint([undeclared], [public]) == []


def test_taint_does_not_fire_on_a_different_tier_than_the_private_one(
        tmp_path: pathlib.Path) -> None:
    """What is confidential is the ASSOCIATION. A public venue record may
    carry the public CORE scheme's tier for the same venue; only the private
    scheme's own number is the leak."""
    private = _private_scheme(tmp_path)
    public = tmp_path / "core.yaml"
    public.write_text("venues:\n- abbreviation: SANER\n  core_tier: 2\n")
    assert no_private_tracked.check_taint([private], [public]) == []


def test_the_live_private_tree_actually_yields_tier_assignments_to_search_for() -> None:
    """A gate that scans nothing always passes.

    `check_taint` returns `[]` immediately when no private file is handed to
    it, and builds an EMPTY assignment table for a scheme whose document does
    not spell its venues as `venues: [{abbreviation, tier}]`. Either would
    leave the pairing check with nothing to look for while still printing a
    PASS, so the live tree's own yield is asserted here rather than assumed.
    """
    profiles = PROJECT / "profiles"
    private = [p for p in profiles.rglob("*") if p.is_file()
               and no_private_tracked.PRIVATE_DIR.search(p.as_posix())]
    assert private, f"no private file under {profiles} -- the taint check is inert"
    # Re-derived the way the gate derives it, so this fails if the gate stops
    # reading the file shape the live tree actually has.
    schemes = {str(doc.get("scheme") or p.stem): doc
               for p in private if p.suffix in (".yaml", ".yml")
               for doc in [coverage_gate.load_mapping(p)]
               if doc.get("disclosure") == "private"}
    assert schemes, "no private file declares `disclosure: private`"
    pairs = 0
    for doc in schemes.values():
        # `list[Any]` exactly as the gate spells it: the private scheme
        # documents are a deliberately schemaless surface
        # (type-system-design §2), and this has to read them the gate's way.
        venue_rows: list[Any] = doc.get("venues") or []
        pairs += sum(1 for v in venue_rows if v.get("tier") is not None)
    assert pairs > 1000, (
        f"the private schemes {sorted(schemes)} yield only {pairs} venue/tier "
        f"pairing(s) for the taint check to look for")


# --------------------------------------------------------------------------
# cv_render_gate.py
#
# MEASURES: a captured baseline (`text.txt`, `pages/p-*.png`, and
# `text-annual-review.txt`) against a fresh compile of the candidate `.tex`,
# over three channels -- text, page count, page pixels -- plus the same text
# channel again with `\ifAnnualReview` flipped ON.
#
# NOT EXERCISED HERE, and deliberately: `compile_tex` (a real `latexmk` run is
# minutes), `normalized_text`'s `pdftotext` call, `page_images`' `pdftoppm`
# call, and `capture` -- so the gate's dependence on those three binaries, its
# `-halt-on-error` behaviour, and the fidelity of a 150dpi render are all
# unpinned by this suite. What is pinned is every comparison the gate makes
# once those three have produced bytes, plus the toggle rewrite, which is a
# pure text transform and needs no TeX at all.
# --------------------------------------------------------------------------

TEX_WITH_TOGGLE = (
    "\\documentclass{article}\n"
    "\\newif\\ifAnnualReview\n"
    "\\AnnualReviewtrue\n"
    "\\AnnualReviewfalse\n"
    "\\begin{document}Hi\\end{document}\n")


def test_annual_review_variant_flips_the_toggle_without_touching_the_source(
        tmp_path: pathlib.Path) -> None:
    """The branch the gate could not see until 261221.

    The CV sets the toggle both ways on consecutive lines and the later
    assignment wins, so the default build renders it OFF. The variant must
    neutralise the OFF assignment -- exactly what the author does by hand --
    and must leave the original `.tex` alone, since the default render is
    compiled from it in the same run.
    """
    tex = tmp_path / "cv.tex"
    tex.write_text(TEX_WITH_TOGGLE)
    out = cv_render_gate.annual_review_variant(tex, tmp_path / "variant" / "cv.tex")
    assert out is not None
    body = out.read_text()
    assert "%\\AnnualReviewfalse" in body
    assert "\n\\AnnualReviewfalse" not in body, "the OFF assignment still wins"
    assert "\\AnnualReviewtrue" in body, "the ON assignment was lost too"
    assert tex.read_text() == TEX_WITH_TOGGLE, "the source .tex was mutated"


def test_annual_review_variant_is_absent_when_the_cv_has_no_toggle(
        tmp_path: pathlib.Path) -> None:
    tex = tmp_path / "cv.tex"
    tex.write_text("\\documentclass{article}\\begin{document}Hi\\end{document}\n")
    assert cv_render_gate.annual_review_variant(tex, tmp_path / "v" / "cv.tex") is None


def test_the_footer_date_is_the_one_difference_that_is_never_a_finding() -> None:
    """`\\today` moves on every compile, so it is scrubbed before comparison
    rather than explained away in every report."""
    scrubbed = cv_render_gate.VOLATILE[0].sub(
        "<VOLATILE>", "Last updated: December 22, 2026\nRest of page\n")
    assert scrubbed == "<VOLATILE>\nRest of page\n"


def _baseline(dest: pathlib.Path, *, text: str, pages: list[bytes],
              annual_review: str | None) -> pathlib.Path:
    (dest / "pages").mkdir(parents=True)
    (dest / "text.txt").write_text(text)
    for i, body in enumerate(pages, start=1):
        (dest / "pages" / f"p-{i:02d}.png").write_bytes(body)
    if annual_review is not None:
        (dest / "text-annual-review.txt").write_text(annual_review)
    return dest


def _stub_compiler(monkeypatch: pytest.MonkeyPatch, *, text: str,
                   annual_review: str, pages: list[bytes]) -> None:
    """Drive `compare` with the three external binaries replaced.

    The candidate's `\\ifAnnualReview` build is told apart by its output
    directory, which `compare` nests under `annual-review/` -- the same signal
    the gate itself uses to keep the two renders apart.
    """
    def fake_compile(tex: pathlib.Path, out_dir: pathlib.Path) -> pathlib.Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        pdf = out_dir / (tex.stem + ".pdf")
        pdf.write_bytes(b"%PDF-stub\n")
        return pdf

    def fake_text(pdf: pathlib.Path) -> str:
        return annual_review if "annual-review" in pdf.parts else text

    def fake_pages(pdf: pathlib.Path, dest: pathlib.Path) -> list[pathlib.Path]:
        dest.mkdir(parents=True, exist_ok=True)
        for i, body in enumerate(pages, start=1):
            (dest / f"p-{i:02d}.png").write_bytes(body)
        return sorted(dest.glob("p-*.png"))

    monkeypatch.setattr(cv_render_gate, "compile_tex", fake_compile)
    monkeypatch.setattr(cv_render_gate, "normalized_text", fake_text)
    monkeypatch.setattr(cv_render_gate, "page_images", fake_pages)


@pytest.fixture
def cv_case(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path, pathlib.Path]:
    """-> (baseline dir, candidate .tex, work dir) for a 2-page CV."""
    base = _baseline(tmp_path / "baseline", text="Davis CV\nICSE 2026\n",
                     pages=[b"page-one", b"page-two"],
                     annual_review="Davis CV\nICSE 2026 [ICSE'26]\n")
    tex = tmp_path / "cv.tex"
    tex.write_text(TEX_WITH_TOGGLE)
    return base, tex, tmp_path / "work"


def test_cv_gate_passes_an_unchanged_render(
        cv_case: tuple[pathlib.Path, pathlib.Path, pathlib.Path],
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """Negative control across all four channels at once."""
    base, tex, work = cv_case
    _stub_compiler(monkeypatch, text="Davis CV\nICSE 2026\n",
                   annual_review="Davis CV\nICSE 2026 [ICSE'26]\n",
                   pages=[b"page-one", b"page-two"])
    code = cv_render_gate.compare(base, tex, work)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "PASS -- the rendered CV is unchanged" in out


def test_cv_gate_fails_on_a_dropped_coauthor(
        cv_case: tuple[pathlib.Path, pathlib.Path, pathlib.Path],
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """The text channel: what a reader sees changed."""
    base, tex, work = cv_case
    _stub_compiler(monkeypatch, text="Davis CV\nICSE 2026 (one author fewer)\n",
                   annual_review="Davis CV\nICSE 2026 [ICSE'26]\n",
                   pages=[b"page-one", b"page-two"])
    code = cv_render_gate.compare(base, tex, work)
    out = capsys.readouterr().out
    _assert_refused(code, out, names="TEXT: 2 differing line(s)")


def test_cv_gate_localizes_a_pixel_change_to_a_page(
        cv_case: tuple[pathlib.Path, pathlib.Path, pathlib.Path],
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """The pixel channel, whose declared value is LOCALIZATION: a changed font
    or rule weight that `pdftotext` normalizes away, named to a page."""
    base, tex, work = cv_case
    _stub_compiler(monkeypatch, text="Davis CV\nICSE 2026\n",
                   annual_review="Davis CV\nICSE 2026 [ICSE'26]\n",
                   pages=[b"page-one", b"page-two-RESTYLED"])
    code = cv_render_gate.compare(base, tex, work)
    out = capsys.readouterr().out
    _assert_refused(code, out, names="PIXELS: 1 of 2 page(s) differ: p-02.png")
    assert "TEXT: identical" in out, (
        f"this injection must be invisible to the text channel:\n{out}")


def test_cv_gate_fails_when_the_page_count_moves(
        cv_case: tuple[pathlib.Path, pathlib.Path, pathlib.Path],
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    base, tex, work = cv_case
    _stub_compiler(monkeypatch, text="Davis CV\nICSE 2026\n",
                   annual_review="Davis CV\nICSE 2026 [ICSE'26]\n",
                   pages=[b"page-one", b"page-two", b"page-three"])
    code = cv_render_gate.compare(base, tex, work)
    out = capsys.readouterr().out
    _assert_refused(code, out, names="PAGES: count changed 2 -> 3")


def test_cv_gate_fails_on_a_defect_visible_only_in_the_annual_review_branch(
        cv_case: tuple[pathlib.Path, pathlib.Path, pathlib.Path],
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """§R.3/§R.4, the defect that shipped.

    The exporter stopped emitting venue acronyms into
    `\\AnnualReviewHighlight`'s second argument -- 71 of 81 lost -- and that
    argument is ONLY typeset with the toggle on. Text, pixels and page count
    were all identical for a CV that had silently lost its venue tags. This
    seeds exactly that: the default render matches, the ON branch does not.
    """
    base, tex, work = cv_case
    _stub_compiler(monkeypatch, text="Davis CV\nICSE 2026\n",
                   annual_review="Davis CV\nICSE 2026 [2026]\n",
                   pages=[b"page-one", b"page-two"])
    code = cv_render_gate.compare(base, tex, work)
    out = capsys.readouterr().out
    assert "TEXT: identical" in out and "PIXELS: all 2 pages identical" in out, (
        f"the default render must be clean, or this is not the §R.4 defect:\n{out}")
    _assert_refused(code, out, names="ANNUAL REVIEW: 2 differing line(s)")


def test_cv_gate_fails_when_the_toggle_vanishes_from_the_candidate(
        cv_case: tuple[pathlib.Path, pathlib.Path, pathlib.Path],
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str]) -> None:
    """A conditional the gate cannot see is a conditional that can rot -- so
    losing the conditional itself has to be a finding, not a quiet reversion
    to single-variant comparison."""
    base, tex, work = cv_case
    tex.write_text("\\documentclass{article}\\begin{document}Hi\\end{document}\n")
    _stub_compiler(monkeypatch, text="Davis CV\nICSE 2026\n",
                   annual_review="unused", pages=[b"page-one", b"page-two"])
    code = cv_render_gate.compare(base, tex, work)
    out = capsys.readouterr().out
    _assert_refused(code, out, names="ANNUAL REVIEW: the toggle VANISHED")


def test_cv_gate_refuses_to_compare_against_a_missing_baseline(
        tmp_path: pathlib.Path) -> None:
    """A baseline is a human decision. Comparing against nothing must raise,
    never pass -- the shape every other `always passes` finding here has."""
    with pytest.raises(SystemExit, match="no baseline"):
        cv_render_gate.compare(tmp_path / "absent", tmp_path / "cv.tex",
                               tmp_path / "work")


# --------------------------------------------------------------------------
# site_render_gate.py
#
# MEASURES: a JSON snapshot of the text of every `*.md` under the site root
# and its `_pages/` that carries a GENERATED banner, versus the same files
# live. Blocks are compared in document order; a markdown list is compared as
# a SET, everything else as an exact sequence.
#
# NOT EXERCISED HERE: nothing in this gate shells out, so `main` is driven
# end to end below. What remains unpinned is whether Jekyll RENDERS the
# compared markdown the way a reader sees it -- the gate compares sources,
# not built HTML, so a layout or include change is outside what it can see.
# --------------------------------------------------------------------------

PAGE = """---
title: Publications
---
<!-- GENERATED by export/site_publications.py -->

## Publications

1. *A Title*.
   James C. Davis, Dongyoon Lee.
   ICSE 2026.
1. *Another Title*.
   James C. Davis.
   SANER 2026.
"""


def test_site_gate_tolerates_a_reordered_list() -> None:
    """The one allowed difference: "the website does not change at all except
    possibly re-ordering of a list". Reported, never failed -- silence would
    hide a sort key quietly changing under the page."""
    want = "intro\n\n- alpha\n- beta\n- gamma\n"
    got = "intro\n\n- gamma\n- alpha\n- beta\n"
    findings, reorders = site_render_gate.compare_text(want, got)
    assert findings == []
    assert reorders == ["list of 3 item(s) reordered"]


def test_site_gate_tolerates_a_reorder_that_carries_continuation_lines() -> None:
    """The bug `split_blocks` is named for. The publications page writes each
    entry as `1. *Title*.` plus indented author and venue lines; treating the
    continuations as standalone lines made a pure reorder look like ten
    content changes, because the items swapped cleanly and their continuations
    were then compared position by position."""
    swapped = PAGE.replace(
        "1. *A Title*.\n   James C. Davis, Dongyoon Lee.\n   ICSE 2026.\n", "")
    swapped = swapped.replace(
        "1. *Another Title*.\n   James C. Davis.\n   SANER 2026.\n",
        "1. *Another Title*.\n   James C. Davis.\n   SANER 2026.\n"
        "1. *A Title*.\n   James C. Davis, Dongyoon Lee.\n   ICSE 2026.\n")
    findings, reorders = site_render_gate.compare_text(PAGE, swapped)
    assert findings == [], findings
    assert reorders == ["list of 2 item(s) reordered"]


def test_site_gate_fails_when_a_list_item_loses_an_author() -> None:
    """The bounded half of the allowance: a reordered publication list passes,
    a publication that gained or lost an author does not. The author sits on a
    CONTINUATION line, so this also proves the continuation is part of the
    item rather than ignored with it."""
    lost = PAGE.replace("James C. Davis, Dongyoon Lee.", "James C. Davis.")
    findings, reorders = site_render_gate.compare_text(PAGE, lost)
    assert reorders == []
    assert any(f.startswith("list item LOST:") for f in findings), findings
    assert any(f.startswith("list item GAINED:") for f in findings), findings


def test_site_gate_fails_when_a_line_outside_a_list_changes() -> None:
    want, got = "## Publications\n\ntext\n", "## Selected Publications\n\ntext\n"
    findings, _ = site_render_gate.compare_text(want, got)
    assert any("line changed" in f for f in findings), findings


def test_site_gate_fails_when_a_list_becomes_prose() -> None:
    """Block kind is compared before block content, so a list flattened into
    paragraphs is one structural finding rather than N content ones."""
    findings, _ = site_render_gate.compare_text("head\n\n- alpha\n", "head\n\nalpha\n")
    assert findings == ["block 2: list became line"], findings


def test_site_gate_treats_composed_and_decomposed_accents_as_the_same_text() -> None:
    """The site's YAML stores accented names DECOMPOSED and the CV extractor
    emits them COMPOSED, on 27 entries. Comparing bytes would report a
    faithful re-render as 27 content changes."""
    findings, reorders = site_render_gate.compare_text(
        "- Hasan C\u0327akar\n", "- Hasan \u00c7akar\n")
    assert (findings, reorders) == ([], [])


FUNDING_PAGE = """---
title: Funding
---
<!-- GENERATED by export/site_funding.py -->

## Funding

- NSF, 2026.
"""


@pytest.fixture
def site(tmp_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """-> (site root, baseline path): two generated pages and one authored.

    Two generated pages rather than one, and one at each of the roots the gate
    globs (`*.md` and `_pages/*.md`). With a single generated page, deleting
    it leaves the site with none, and the `scans nothing` guard raises before
    the per-page compare runs -- so a one-page fixture cannot reach the
    PAGE DISAPPEARED branch at all.
    """
    root = tmp_path / "site"
    (root / "_pages").mkdir(parents=True)
    (root / "_pages" / "publications.md").write_text(PAGE)
    (root / "funding.md").write_text(FUNDING_PAGE)
    (root / "about.md").write_text("---\ntitle: About\n---\nHand written.\n")
    return root, tmp_path / "site-baseline.json"


def _run_site(mode: str, site: pathlib.Path, baseline: pathlib.Path,
              capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = site_render_gate.main([mode, "--site", str(site), "--baseline", str(baseline)])
    return code, capsys.readouterr().out


def test_site_gate_passes_an_unchanged_page(
        site: tuple[pathlib.Path, pathlib.Path],
        capsys: pytest.CaptureFixture[str]) -> None:
    root, baseline = site
    assert _run_site("capture", root, baseline, capsys)[0] == 0
    code, out = _run_site("compare", root, baseline, capsys)
    assert code == 0, out
    assert "PASS -- every generated page renders the same content" in out


def test_site_gate_fails_when_a_generated_page_disappears(
        site: tuple[pathlib.Path, pathlib.Path],
        capsys: pytest.CaptureFixture[str]) -> None:
    """A page vanishing is the volume-loss shape at page granularity: nothing
    about the remaining pages changed, so every content compare is clean."""
    root, baseline = site
    _run_site("capture", root, baseline, capsys)
    (root / "_pages" / "publications.md").unlink()
    code, out = _run_site("compare", root, baseline, capsys)
    _assert_refused(code, out, names="PAGE DISAPPEARED")
    assert "funding.md" in out, f"the surviving page should still be compared:\n{out}"


def test_site_gate_refuses_when_every_generated_page_vanishes_at_once(
        site: tuple[pathlib.Path, pathlib.Path],
        capsys: pytest.CaptureFixture[str]) -> None:
    """The same loss taken to its limit routes through the `scans nothing`
    guard instead of PAGE DISAPPEARED -- a refusal either way, which is what
    matters, but by `SystemExit` and with a message that points at the site
    root rather than at the baseline it no longer matches."""
    root, baseline = site
    _run_site("capture", root, baseline, capsys)
    (root / "_pages" / "publications.md").unlink()
    (root / "funding.md").unlink()
    with pytest.raises(SystemExit, match="no generated pages"):
        _run_site("compare", root, baseline, capsys)


def test_site_gate_fails_when_a_generated_page_loses_an_entry(
        site: tuple[pathlib.Path, pathlib.Path],
        capsys: pytest.CaptureFixture[str]) -> None:
    root, baseline = site
    _run_site("capture", root, baseline, capsys)
    (root / "_pages" / "publications.md").write_text(
        PAGE.replace("1. *Another Title*.\n   James C. Davis.\n   SANER 2026.\n", ""))
    code, out = _run_site("compare", root, baseline, capsys)
    _assert_refused(code, out, names="list item LOST:   1. *Another Title*.")


def test_site_gate_does_not_adopt_a_page_without_a_generated_banner(
        site: tuple[pathlib.Path, pathlib.Path],
        capsys: pytest.CaptureFixture[str]) -> None:
    """The banner is what keeps a hand-maintained page out of the gate. Said
    out loud here because it is also the gate's blind spot: rewriting an
    authored page is invisible, and a generated page that LOSES its banner
    silently leaves the baseline."""
    root, baseline = site
    _run_site("capture", root, baseline, capsys)
    (root / "about.md").write_text("---\ntitle: About\n---\nRewritten entirely.\n")
    code, out = _run_site("compare", root, baseline, capsys)
    assert code == 0, out
    assert "about.md" not in out


def test_site_gate_refuses_a_site_with_no_generated_page(
        tmp_path: pathlib.Path) -> None:
    """"A gate that scans nothing always passes" -- the gate's own words, and
    the reason this raises instead of reporting zero findings."""
    (tmp_path / "about.md").write_text("Hand written.\n")
    with pytest.raises(SystemExit, match="no generated pages"):
        site_render_gate.main(["compare", "--site", str(tmp_path),
                               "--baseline", str(tmp_path / "b.json")])
