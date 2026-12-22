"""Install the generated website data over the live files, reporting the delta.

The exporters stage their output in `build/`; something has to put it where
Jekyll reads it. That something was a human running `cp`, which is the third
instance of the defect class this project keeps hitting: a step outside the
pipeline runs only when someone remembers, and everything downstream reports
success over whatever the last manual run left behind.

It was also the slowest to notice, because `cp` does not fail. The live
`data/publications.yaml` had drifted eight entries from what the pipeline
produced -- em-dashes still written as LaTeX `---`, CERIAS poster titles still
carrying the venue the records had already split out -- and nothing anywhere
said so. The generated side was RIGHT and unused.

Staging in `build/` is kept rather than writing straight to the live path, for
two reasons: this exporter's own input is the live file it would overwrite, and
a staged artifact gives a review point before the website changes. So the copy
is a stage, not a habit.
"""

from __future__ import annotations

import argparse
import pathlib
import shutil
import sys
from collections.abc import Mapping

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import load_site_reference   # noqa: E402  (path set above)

# staged artifact -> the live file it replaces
INSTALL: dict[str, str] = {
    "build/site-publications.yaml": "publications.yaml",
    "build/site-funding.yaml": "funding.yaml",
}

# One entry on either side of the delta. `Mapping[str, object]` because this
# installer compares a PUBLICATION row against a publication row and a GRANT
# row against a grant row without knowing which file it is holding, and the
# only two things it does with a row are read its `id` and compare it for
# equality. `object` rather than `Any` so neither read can be used unnarrowed.
Entry = Mapping[str, object]


def _entries(path: pathlib.Path) -> dict[str, Entry]:
    """Top-level records keyed by id, for a per-entry delta rather than a line
    count. A line diff on a re-serialised YAML file is noise.

    Both the staged artifacts and the live files it installs them over are
    `_site-reference`-shaped documents, so the two branches read LITERAL keys
    off a typed document rather than looping over field-name strings -- which
    is also the only form pyright key-checks (C-4).

    No `or {}` on the load: `load_site_reference` goes through `load_mapping`,
    which raises `SystemExit` for anything that is not a mapping, so the old
    default could never fire (`docs/type-system-design.md` §7 finding 12).
    """
    if not path.is_file():
        return {}
    doc = load_site_reference(path)
    if "publications" in doc:
        return {str(r.get("id")): r for r in doc["publications"]}
    if "grants" in doc:
        return {str(r.get("id")): r for r in doc["grants"]}
    return {}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    # Repeatable, because the website data exists in TWO live directories and
    # a single-destination installer let them drift a full generation apart.
    # `generators/_paths.py` supports two layouts on purpose -- the orchestrator
    # one (data at davis-web/data/) and an in-site one (data at <site>/_dev/data/)
    # so the site can regenerate itself standalone -- which means the same facts
    # are published from two files. Installing only the first left the second
    # holding a retired record, seven posters with the venue still folded into
    # the title, and three reports that had since been accepted as conference
    # papers. OBL-PUBS-001 reads the in-site copy, so the push failed on a
    # mismatch between the page and a mirror nothing had updated.
    #
    # The join is named here rather than left to whoever remembers: one install
    # writes every destination, so a stale mirror is not reachable.
    ap.add_argument("--site-data", type=pathlib.Path, required=True,
                    action="append", dest="site_data",
                    help="a live data/ directory Jekyll reads; repeatable")
    ap.add_argument("--dry-run", action="store_true",
                    help="report the delta without writing")
    a = ap.parse_args(argv)

    for d in a.site_data:
        if not d.is_dir():
            print(f"  no such directory: {d}")
            return 1

    total = 0
    for dest in a.site_data:
        for staged_rel, live_name in INSTALL.items():
            staged, live = pathlib.Path(staged_rel), dest / live_name
            if not staged.is_file():
                print(f"  MISSING staged artifact {staged} -- run its exporter first")
                return 1

            # This installer writes no banner of its own -- it copies files that
            # already carry one. So it VERIFIES instead, which makes it the place
            # the convention is actually enforced rather than merely followed.
            # `site_publications.py` shipped without a banner and nobody noticed,
            # because the live file had one: pasted in by hand, months earlier.
            head = "".join(staged.read_text().splitlines(keepends=True)[:5])
            if "GENERATED" not in head:
                print(f"  {staged} has no GENERATED banner -- refusing to install it "
                      f"over {live_name}, because the installed file would then look "
                      f"hand-authored")
                return 1

            before, after = _entries(live), _entries(staged)
            added = sorted(set(after) - set(before))
            removed = sorted(set(before) - set(after))
            changed = sorted(k for k in set(before) & set(after) if before[k] != after[k])
            total += len(added) + len(removed) + len(changed)

            print(f"  {dest}/{live_name}: {len(before)} -> {len(after)} entries")
            for label, ids in (("added", added), ("REMOVED", removed), ("changed", changed)):
                if ids:
                    shown = ", ".join(ids[:10]) + (" ..." if len(ids) > 10 else "")
                    print(f"    {label} {len(ids)}: {shown}")
            if not (added or removed or changed):
                print("    identical -- nothing to install")
                continue

            if a.dry_run:
                print("    dry run -- not written")
                continue
            shutil.copy2(staged, live)
            print(f"    installed -> {live}")

    print(f"\n  {total} entry-level change(s)"
          f"{' (dry run)' if a.dry_run else ' installed'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
