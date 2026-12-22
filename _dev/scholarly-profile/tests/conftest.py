"""Make the generator importable without installing it.

The generator is a set of scripts run by `build.py`, not a package, so there
is no `pip install -e .` to lean on. Both `generator/` and its subpackages go
on the path because the modules import each other by bare name -- `import
roster as roster_mod` -- which is how `build.py` invokes them too. Mirroring
that here means the tests exercise the same import shape production uses.
"""

from __future__ import annotations

import pathlib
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
