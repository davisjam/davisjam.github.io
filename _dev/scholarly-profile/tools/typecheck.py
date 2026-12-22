"""Run pyright and hold the finding count to a ceiling that only ever falls.

Strict mode on this tree starts at 1215 findings, nearly all of them `Any`
propagating out of `yaml.safe_load`. Two ways to land that, and only one of
them works:

  fail at >0 now      every push blocked until the whole conversion is done,
                      so the check gets bypassed on day one and never fires
                      again -- a gate everyone disables is worse than none
  RATCHET             the ceiling is the current count; a change that adds
                      findings fails, a change that removes them lowers the
                      ceiling. Useful from the first run, and strictly
                      monotonic towards zero

The ratchet is the honest version of "drive it to 0": it makes the direction
enforceable today and the destination reachable, rather than asserting a
cleanliness the tree does not have. When the ceiling reaches 0 this becomes an
ordinary fail-on-any-finding gate with no further change.

The ceiling lives in `typecheck-ceiling.json` next to this file, and the tool
REWRITES it when the count drops, so the improvement is recorded in the same
commit that earned it.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
from typing import Any, cast

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parent
CEILING = HERE / "typecheck-ceiling.json"


def _read_ceiling() -> int:
    if not CEILING.is_file():
        return 0
    doc = cast("dict[str, Any]", json.loads(CEILING.read_text()))
    return int(doc.get("max_findings", 0))


def _write_ceiling(count: int, note: str) -> None:
    CEILING.write_text(json.dumps({
        "max_findings": count,
        "note": note,
        "_": "Written by tools/typecheck.py. Lower only; a rise is a failure.",
    }, indent=2) + "\n")


def run_pyright() -> tuple[int, list[dict[str, Any]]]:
    r = subprocess.run(["pyright", "--outputjson"], cwd=PROJECT,
                       capture_output=True, text=True, timeout=900)
    if not r.stdout.strip():
        print("  pyright produced no output; is it installed?\n" + r.stderr[-800:])
        raise SystemExit(2)
    doc = cast("dict[str, Any]", json.loads(r.stdout))
    diags = cast("list[dict[str, Any]]", doc.get("generalDiagnostics", []))
    errors = [d for d in diags if d.get("severity") == "error"]
    return len(errors), errors


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--accept", action="store_true",
                    help="lower the ceiling to the current count")
    ap.add_argument("--top", type=int, default=12,
                    help="how many findings to print")
    a = ap.parse_args(argv)

    count, errors = run_pyright()
    ceiling = _read_ceiling()
    print(f"  pyright: {count} error(s); ceiling {ceiling}")

    # Checked BEFORE the regression branch. `--accept` exists precisely for the
    # case where the count is above the ceiling -- establishing the first
    # baseline, or re-baselining after a deliberate scope change -- and a first
    # draft put it last, where it was unreachable exactly when needed.
    if a.accept:
        _write_ceiling(count, "accepted baseline")
        print(f"  ceiling set to {count}")
        return 0

    if count > ceiling:
        print(f"\n  REGRESSION: {count - ceiling} new type error(s).\n")
        by_file: dict[str, int] = {}
        for d in errors:
            f = str(d.get("file", "")).split("scholarly-profile/")[-1]
            by_file[f] = by_file.get(f, 0) + 1
        for f, n in sorted(by_file.items(), key=lambda kv: -kv[1])[:a.top]:
            print(f"    {n:4d}  {f}")
        print("\n  Fix them, or re-run with --accept if the ceiling is genuinely "
              "the wrong number.")
        return 1

    if count < ceiling:
        _write_ceiling(count, f"lowered from {ceiling}")
        print(f"  ceiling lowered {ceiling} -> {count}; commit "
              f"tools/typecheck-ceiling.json with this change")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
