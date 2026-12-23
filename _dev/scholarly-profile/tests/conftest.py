"""Make the generator importable without installing it.

The generator is a set of scripts run by `build.py`, not a package, so there
is no `pip install -e .` to lean on. Both `generator/` and its subpackages go
on the path because the modules import each other by bare name -- `import
roster as roster_mod` -- which is how `build.py` invokes them too. Mirroring
that here means the tests exercise the same import shape production uses.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

PROJECT = pathlib.Path(__file__).resolve().parent.parent
PROFILE = PROJECT / "profiles" / "davisjam"

for p in (PROJECT,
          PROJECT / "generator",
          PROJECT / "generator" / "ingest",
          PROJECT / "generator" / "migrate",
          PROJECT / "generator" / "export",
          PROJECT / "generator" / "gate"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


# ---------------------------------------------------------------------------
# "Does this record key name something real?" -- shared, because three separate
# checks got it wrong in the same way.
#
# A declared retirement is load-bearing for exactly ONE regeneration cycle: it
# keeps a work out of the CV export, the CV ships without it, and because
# records are ingested FROM the CV the record file is then DELETED. Every check
# that asked "does this key resolve to a live record?" therefore passed when the
# retirement was written and failed one build later, when it had done its job --
# the retirement-resolves check, the stale-declaration check and the
# well-formedness check, in that order.
#
# "No longer a live record" is the intended end state and cannot be the failure.
# The failure is a key that never named anything, which looks identical from the
# current tree. Git tells them apart exactly, so the archive is consulted
# instead of being inferred.
# ---------------------------------------------------------------------------

RECORDS_DIR = PROFILE / "publications" / "public"


def record_key_ever_existed(key: str) -> bool:
    """True if a record file for `key` exists now or ever did.

    The git query is the slow part, so the live check short-circuits it: in the
    overwhelmingly common case the key resolves and no subprocess runs.
    """
    if (RECORDS_DIR / f"{key}.yaml").is_file():
        return True
    seen = subprocess.run(
        ["git", "log", "--all", "--format=", "--name-only", "--",
         str(RECORDS_DIR / f"{key}.yaml")],
        capture_output=True, text=True, timeout=60, cwd=str(PROJECT)).stdout
    return bool(seen.strip())
