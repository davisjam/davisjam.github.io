"""Install the scholarly-profile checks into this repo's git hooks.

Two hooks, split by cost, because a slow pre-commit is a pre-commit people
disable:

    pre-commit   pyright (1.3s) + pytest (2s) -- both local and instant
    pre-push     the same, FATAL, so nothing reaches the remote unchecked

The repo already has a `pre-push` of its own (syntax, record obligations,
axe-core). This appends rather than replaces: the existing checks are load
bearing and were earned the hard way -- the obligations hook exists because
fifteen publications had silently lost fields and reached production.

Idempotent. Re-running updates the block between the markers and leaves
everything else alone, so it is safe to run after the repo's own installer.
"""

from __future__ import annotations

import pathlib
import stat
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parent
REPO = PROJECT.parent.parent

BEGIN = "# >>> scholarly-profile checks >>>"
END = "# <<< scholarly-profile checks <<<"

BLOCK = f'''{BEGIN}
# Types and tests for _dev/scholarly-profile. Fatal: this project rewrites a
# CV and a publication list, and every defect it has produced was a clean run
# with wrong output.
_sp = pathlib.Path(__file__).resolve().parent.parent.parent / "_dev/scholarly-profile"
if _sp.is_dir():
    print("scholarly-profile: types")
    if subprocess.run([sys.executable, "tools/typecheck.py"], cwd=_sp).returncode:
        sys.exit(1)
    print("scholarly-profile: tests")
    if subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"],
                      cwd=_sp).returncode:
        sys.exit(1)
{END}
'''

PRECOMMIT_HEADER = '''#!/usr/bin/env python3
"""Pre-commit gate. Installed by _dev/scholarly-profile/tools/install_hooks.py."""
import pathlib
import subprocess
import sys

'''


def _splice(path: pathlib.Path, header: str) -> str:
    """Insert or refresh the block, preserving whatever else the hook does."""
    if not path.is_file():
        return header + BLOCK
    text = path.read_text()
    if BEGIN in text and END in text:
        head = text[:text.index(BEGIN)]
        tail = text[text.index(END) + len(END):].lstrip("\n")
        return head + BLOCK + tail
    # Appended, so the repo's own checks still run first -- they are cheaper
    # and more specific, and a failure in them is the more useful message.
    needed = [imp for imp in ("import pathlib", "import subprocess", "import sys")
              if imp not in text]
    if needed:
        text = text.rstrip("\n") + "\n\n" + "\n".join(needed) + "\n"
    return text.rstrip("\n") + "\n\n" + BLOCK


def main() -> int:
    hooks = REPO / ".git" / "hooks"
    if not hooks.is_dir():
        print(f"  no git hooks directory at {hooks}")
        return 1

    for name, header in (("pre-commit", PRECOMMIT_HEADER), ("pre-push", "")):
        path = hooks / name
        existed = path.is_file()
        path.write_text(_splice(path, header))
        path.chmod(path.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        print(f"  {'updated' if existed else 'created'} {path}")

    print("\n  both hooks run: tools/typecheck.py then pytest")
    print("  bypass once with `git commit --no-verify` -- and then fix it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
