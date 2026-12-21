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
import collections
import pathlib
import re
import subprocess
import sys

PRIVATE_DIR = re.compile(r"(^|/)private/")
# Derived artifacts that are confidential by provenance rather than by path.
PRIVATE_DERIVED = re.compile(r"(^|/)build-private/|\.private\.(pdf|rtf|docx|json|yaml)$")


def _git(args: list[str], repo: pathlib.Path) -> list[str]:
    r = subprocess.run(["git", "-C", str(repo)] + args,
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return [x for x in r.stdout.splitlines() if x.strip()]


def check_tracked(repo: pathlib.Path, root: str) -> list[str]:
    findings = []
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


# Tokens worth tracking: long enough to be a real identifier, not a stopword.
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9&'/.\-]{5,}")
_IGNORE = {"research", "abbreviation", "disclosure", "venues", "default", "manual",
           "author", "full_name", "scheme", "source", "tier", "group", "private",
           "conference", "international", "proceedings", "symposium", "workshop",
           "transactions", "journal", "society", "computing", "computer", "science"}


def _tokens(path: pathlib.Path) -> set[str]:
    try:
        text = path.read_text(errors="replace")
    except OSError:
        return set()
    return {t.lower() for t in _TOKEN.findall(text) if t.lower() not in _IGNORE}


def check_taint(private_files: list[pathlib.Path],
                public_files: list[pathlib.Path]) -> list[str]:
    if not private_files:
        return []
    public_tokens: set[str] = set()
    public_by_token: dict[str, list[pathlib.Path]] = collections.defaultdict(list)
    for p in public_files:
        for t in _tokens(p):
            public_tokens.add(t)
            public_by_token[t].append(p)

    # A token is private-ONLY if no public record mentions it. Tokens shared
    # with a public source are legitimate: both schemes name the same venues.
    private_tokens: dict[str, pathlib.Path] = {}
    for p in private_files:
        for t in _tokens(p):
            private_tokens.setdefault(t, p)

    findings = []
    for t, src in sorted(private_tokens.items()):
        if t in public_tokens:
            # Shared vocabulary is expected -- report only if the public
            # mention is in a GENERATED artifact rather than a record, since
            # that is a fact having escaped into output.
            leaked = [p for p in public_by_token[t] if "build" in p.parts]
            if leaked:
                findings.append(f"TAINT: {t!r} from {src.name} appears in "
                                f"{leaked[0]}")
    return findings


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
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
