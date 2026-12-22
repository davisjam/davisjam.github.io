"""Render the website's funding data FROM the grant records.

Adapter, like the publications one: it emits the shape the site generators
already consume, so they run unchanged.

The four grants the website was missing -- the ECE curriculum reform, a
Provost GenAI grant, the VEIL programme and an Intel equipment gift, about
$250k of James's own share -- appear simply by being in the records. That is
the point of the single source: a grant recorded once shows up everywhere it
belongs, rather than waiting for someone to remember the funding page.

The MONEY is deliberately NOT emitted. The CV reports a total, an
institution share and an own share; the website has never shown amounts and
publishing them is a decision, not a side effect of the migration.

Editorial fields the records do not model -- `projects` tags and the prose
`note` -- are carried from the existing file, the same arrangement used for
publications.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import load_mapping, load_publication   # noqa: E402  (path set above)
from _titles import norm_title            # noqa: E402  (path set above)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--records", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/grants/public"))
    ap.add_argument("--reference", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args(argv)

    ref = load_mapping(a.reference)
    by_id = {g["id"]: g for g in ref["grants"]}
    by_num = {str(g.get("number")): g for g in ref["grants"] if g.get("number")}
    by_title = {norm_title(g.get("title")): g for g in ref["grants"]}

    recs = [load_publication(f) for f in sorted(a.records.glob("*.yaml"))]
    out, added = [], []
    used_ids = set()
    counters: dict[str, int] = {}
    for g in ref["grants"]:
        pre, _, n = g["id"].rpartition("-")
        if n.isdigit():
            counters[pre] = max(counters.get(pre, 0), int(n))

    for rec in recs:
        src = (by_id.get(rec.get("_site_id"))
               or by_num.get(str(rec.get("number", "")))
               or by_title.get(norm_title(rec.get("title"))) or {})
        if src:
            used_ids.add(src["id"])
            gid = src["id"]
        else:
            # The CV numbers INTERNAL grants IG-, external G-, gifts GK-.
            # Giving a Purdue-internal award a G- id inflated the external
            # count and tripped the CV-parity check, which counts prefixes.
            sponsor = str(rec.get("sponsor") or "")
            internal = bool(re.search(r"(?i)purdue|provost|\bECE\b|VEIL|college of",
                                      sponsor))
            prefix = "IG" if internal else "G"
            counters[prefix] = counters.get(prefix, 0) + 1
            gid = f"{prefix}-{counters[prefix]}"
            added.append(f"[{gid}] {rec.get('title', '')[:46]}")

        g = {"id": gid,
             "sponsor": rec.get("sponsor") or src.get("sponsor"),
             "title": rec.get("title") or src.get("title"),
             "role": str(rec.get("role") or src.get("role") or "").split(" (")[0] or None}
        if rec.get("number"):
            g["number"] = rec["number"]
        # Fall back to the website's dates. Emitting only the CV's left five
        # grants with no start year at all, which OBL-FUND-004 catches
        # because any date-ordered view then mis-sorts or drops them.
        if rec.get("start_year") or src.get("start"):
            g["start"] = rec.get("start_year") or src["start"]
        if rec.get("end_year") or src.get("end"):
            g["end"] = rec.get("end_year") or src["end"]
        if rec.get("url") or src.get("url"):
            g["url"] = rec.get("url") or src["url"]
        if rec.get("category"):
            g["category"] = rec["category"]
        # Editorial, not derivable from a grant record.
        for f in ("projects", "note", "kind"):
            if src.get(f) is not None:
                g[f] = src[f]
        out.append({k: v for k, v in g.items() if v is not None})

    order = {g["id"]: i for i, g in enumerate(ref["grants"])}
    out.sort(key=lambda g: order.get(g["id"], 10_000))
    doc = {"schema_version": ref.get("schema_version", 1)}
    if ref.get("projects_legend") is not None:
        doc["projects_legend"] = ref["projects_legend"]
    doc["grants"] = out

    banner = ("# GENERATED from the records in _dev/scholarly-profile/profiles/<id>/grants/\n"
              "# by generator/export/site_funding.py. Hand edits will be overwritten.\n"
              "# Amounts are deliberately NOT published here; the records hold them.\n")
    a.out.write_text(banner + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=120))
    dropped = [i for i in by_id if i not in used_ids]
    print(f"  {len(out)} grants -> {a.out}  (reference had {len(ref['grants'])})")
    print(f"  {len(added)} NEW to the website:")
    for x in added:
        print(f"    {x}")
    print(f"  reference grants with no record: {dropped or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
