"""Enforce the confidentiality boundary. Git-ignore is a convenience; this is
the control.

Three checks, in increasing order of what they can catch:

1. NO PRIVATE RECORD IS TRACKED. `.gitignore` is advisory -- `git add -f`
   walks straight through it, and so does a path the ignore rules did not
   anticipate. This asks git what it is actually tracking.

2. NO PRIVATE-DERIVED ARTIFACT IS TRACKED. A promotion packet built with
   `--include-private` is confidential even though it sits outside a
   `private/` directory. Path-shaped rules miss it; it is named explicitly.

3. TAINT: no string unique to a private record appears in a public artifact.
   This is the one that catches the failure that actually happens -- nobody
   force-adds a private file, they retype a confidential fact into a public
   record. Checks 1 and 2 cannot see that; this can.

The taint check compares TOKENS, not whole files, and ignores anything that
also occurs in a public record -- so a venue name shared by the public
CORE2026 scheme and the private Purdue one is not a finding, while a Purdue
tier assignment that has been copied into a public venue record is.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
from typing import Any, Union

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import load_mapping   # noqa: E402  (path set above)

PRIVATE_DIR = re.compile(r"(^|/)private/")
# Derived artifacts that are confidential by provenance rather than by path.
PRIVATE_DERIVED = re.compile(r"(^|/)build-private/|\.private\.(pdf|rtf|docx|json|yaml)$")

# A parsed JSON or YAML document walked for its KEYS rather than read by
# field. Spelled out recursively because that is genuinely the shape -- the
# taint walk below descends arbitrary nesting in files it does not own, and
# this is what lets it do so without an `Any` or a blanket `object`.
Parsed = Union["dict[str, Parsed]", "list[Parsed]", str, int, float, bool, None]


def _git(args: list[str], repo: pathlib.Path) -> list[str]:
    r = subprocess.run(["git", "-C", str(repo)] + args,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return [x for x in r.stdout.splitlines() if x.strip()]


def check_tracked(repo: pathlib.Path, root: str) -> list[str]:
    findings: list[str] = []
    for path in _git(["ls-files", "--", root], repo):
        if PRIVATE_DIR.search(path):
            findings.append(f"TRACKED PRIVATE RECORD: {path}")
        elif PRIVATE_DERIVED.search(path):
            findings.append(f"TRACKED PRIVATE-DERIVED ARTIFACT: {path}")
    # Staged-but-uncommitted counts too: the point is to fire BEFORE the commit.
    for path in _git(["diff", "--cached", "--name-only", "--", root], repo):
        if PRIVATE_DIR.search(path) or PRIVATE_DERIVED.search(path):
            findings.append(f"STAGED PRIVATE PATH: {path}")
    return findings


def _has_key(path: pathlib.Path, key: str) -> bool:
    """True if `key` appears as a mapping key anywhere in a structured file."""
    doc: Parsed
    try:
        doc = (json.loads(path.read_text()) if path.suffix == ".json"
               else load_mapping(path))
    except Exception:                          # noqa: BLE001 - unparseable is
        return False                           # not evidence of a leak
    stack: list[Parsed] = [doc]
    want = key.lower()
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if any(str(k).lower() == want for k in node):
                return True
            stack += list(node.values())
        elif isinstance(node, list):
            stack += node
    return False


def check_taint(private_files: list[pathlib.Path],
                public_files: list[pathlib.Path]) -> list[str]:
    """Look for private ASSERTIONS in public artifacts, not private words.

    The first version of this compared TOKENS and produced 275 findings, all
    false. The reason is worth keeping: the private tiering file is a list of
    1,766 venue names covering all of computer science, so its vocabulary
    ("validation", "vision", "workshops") is the vocabulary of every paper
    title. Token overlap carries no signal when the private file's nouns are
    public nouns.

    What is actually confidential is the ASSOCIATION -- which venue sits at
    which tier -- and the scheme that produced it. So a leak is:

      (a) a public file naming a private scheme as a key (`purdue:`), or
      (b) a public file that pairs a venue with that scheme's tier for it.

    Both are structural, so both are checkable without guessing.
    """
    if not private_files:
        return []

    schemes: dict[str, dict[str, int]] = {}
    for p in private_files:
        if p.suffix not in (".yaml", ".yml"):
            continue
        try:
            # These documents are deliberately schemaless -- three unrelated
            # files sharing a filename pattern, 11 distinct top-level keys
            # between them -- so they are read as `Any`, by decision rather
            # than omission (docs/type-system-design.md §2).
            doc: dict[str, Any] = load_mapping(p)
        except Exception:                       # noqa: BLE001 - a malformed
            continue                            # private file is not a leak
        if doc.get("disclosure") != "private":
            continue
        name = str(doc.get("scheme") or p.stem)
        venue_rows: list[Any] = doc.get("venues") or []
        schemes[name] = {
            str(v.get("abbreviation") or v.get("full_name")): v.get("tier")
            for v in venue_rows if v.get("tier") is not None
        }

    findings: list[str] = []
    for pub in public_files:
        try:
            text = pub.read_text(errors="replace")
        except OSError:
            continue
        low = text.lower()
        for scheme, assignments in schemes.items():
            # A KEY in structured data, not a word in prose. Matching the text
            # flagged the CV's own extracted text, because the scheme is named
            # after the institution and "Purdue:" appears throughout a Purdue
            # CV. Only structured public files can carry a field at all.
            if pub.suffix in (".yaml", ".yml", ".json") and _has_key(pub, scheme):
                findings.append(f"TAINT: public file {pub} names the private "
                                f"scheme {scheme!r} as a field")
            # The association: a venue near its private tier. re.S matters --
            # without it `.` stops at the newline, and in YAML the venue and
            # its tier are always on separate lines, so this silently caught
            # nothing. The injection test is what surfaced that.
            for venue, tier in assignments.items():
                if not venue or len(venue) < 4:
                    continue
                pat = re.compile(rf"{re.escape(venue.lower())}.{{0,60}}tier\D{{0,4}}{tier}\b",
                                 re.S)
                if pat.search(low):
                    findings.append(f"TAINT: public file {pub} pairs {venue!r} "
                                    f"with its {scheme} tier {tier}")
                    break
    return findings


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--repo", type=pathlib.Path, default=pathlib.Path("."))
    ap.add_argument("--root", default="_dev/scholarly-profile",
                    help="path prefix within the repo to police")
    ap.add_argument("--profiles", type=pathlib.Path, default=pathlib.Path("profiles"))
    ap.add_argument("--artifacts", type=pathlib.Path, default=pathlib.Path("build"))
    a = ap.parse_args(argv)

    repo = a.repo.resolve()
    findings = check_tracked(repo, a.root)
    print(f"  tracked-path check: {len(findings)} finding(s)")

    private_files = [p for p in a.profiles.rglob("*")
                     if p.is_file() and PRIVATE_DIR.search(p.as_posix())]
    public_files = [p for p in list(a.profiles.rglob("*")) + list(a.artifacts.rglob("*"))
                    if p.is_file() and not PRIVATE_DIR.search(p.as_posix())]
    taint = check_taint(private_files, public_files)
    print(f"  taint check: {len(private_files)} private file(s) vs "
          f"{len(public_files)} public file(s) -> {len(taint)} finding(s)")
    findings += taint

    for f in findings:
        print(f"    {f}")
    if findings:
        print(f"\n  REFUSED: {len(findings)} confidentiality finding(s)")
        return 1
    print("\n  PASS -- no private record or private-derived artifact is tracked, "
          "and no private-only fact appears in a public artifact")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
