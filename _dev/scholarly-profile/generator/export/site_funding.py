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
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (SiteId, SiteRefGrant,   # noqa: E402  (path set above)
                     load_grants, load_site_reference)
from _grants import is_internal_sponsor    # noqa: E402  (path set above)
from _titles import norm_title            # noqa: E402  (path set above)

# One adapted row on its way to `funding.yaml`. A MAPPING rather than a record
# shape, for the same reason `export/site_publications.py`'s `SiteRow` is:
# the editorial carry loop below
# writes field names out of a tuple, so the key set is not knowable at author
# time. `object` rather than `Any` keeps every read honest.
GrantRow = dict[str, object]


def reference_id(row: SiteRefGrant) -> SiteId:
    """The site id a reference grant is joined on.

    All 24 live rows carry one. A row without one cannot be matched to a
    record, carried, counted as dropped or ordered -- every use below is a join
    on this field -- so an absent id is a hard failure rather than a row that
    silently matches nothing.
    """
    if "id" not in row:
        raise SystemExit(f"reference grant with no `id`: {row.get('title') or row}")
    return row["id"]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--records", type=pathlib.Path,
                    default=pathlib.Path("profiles/davisjam/grants/public"))
    ap.add_argument("--reference", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    a = ap.parse_args(argv)

    ref = load_site_reference(a.reference)
    if "grants" not in ref:
        raise SystemExit(f"{a.reference}: no `grants:` list -- there is nothing "
                         f"to carry the unmigrated fields from")
    ref_grants = ref["grants"]
    by_id = {reference_id(g): g for g in ref_grants}
    by_num = {str(g.get("number")): g for g in ref_grants if g.get("number")}
    by_title = {norm_title(g.get("title")): g for g in ref_grants}

    # `load_grants`, not `load_publication`: these are GRANT records, and
    # reading them as publications is what made `category` and `number` read as
    # fields a publication does not have (`docs/type-system-design.md` §7
    # finding 8).
    recs = load_grants(a.records)
    out: list[GrantRow] = []
    added: list[str] = []
    used_ids: set[SiteId] = set()
    counters: dict[str, int] = {}
    for ref_grant in ref_grants:
        pre, _, n = reference_id(ref_grant).rpartition("-")
        if n.isdigit():
            counters[pre] = max(counters.get(pre, 0), int(n))

    for rec in recs:
        sid = rec.get("_site_id")
        src: SiteRefGrant = ((by_id.get(sid) if sid is not None else None)
                             or by_num.get(str(rec.get("number", "")))
                             or by_title.get(norm_title(rec.get("title"))) or {})
        if src:
            gid = reference_id(src)
            used_ids.add(gid)
        else:
            # The CV numbers INTERNAL grants IG-, external G-, gifts GK-.
            # Giving a Purdue-internal award a G- id inflated the external
            # count and tripped the CV-parity check, which counts prefixes.
            # The rule lives in `_grants.py`: the CV exporter needs the same
            # three-way split to pick which list an entry belongs in, and two
            # copies of a classification is the drift `_titles.py` exists for.
            prefix = "IG" if is_internal_sponsor(rec.get("sponsor")) else "G"
            counters[prefix] = counters.get(prefix, 0) + 1
            gid = f"{prefix}-{counters[prefix]}"
            added.append(f"[{gid}] {rec.get('title', '')[:46]}")

        g: GrantRow = {"id": gid,
                       "sponsor": rec.get("sponsor") or src.get("sponsor"),
                       "title": rec.get("title") or src.get("title"),
                       "role": str(rec.get("role") or src.get("role") or "").split(" (")[0] or None}
        if rec.get("number"):
            g["number"] = rec.get("number")
        # Fall back to the website's dates. Emitting only the CV's left five
        # grants with no start year at all, which OBL-FUND-004 catches
        # because any date-ordered view then mis-sorts or drops them.
        if rec.get("start_year") or src.get("start"):
            g["start"] = rec.get("start_year") or src.get("start")
        if rec.get("end_year") or src.get("end"):
            g["end"] = rec.get("end_year") or src.get("end")
        if rec.get("url") or src.get("url"):
            g["url"] = rec.get("url") or src.get("url")
        if rec.get("category"):
            g["category"] = rec.get("category")
        # Editorial, not derivable from a grant record. Read out of a WIDENED
        # copy of the reference row: the field names come from a tuple, and
        # C-4 measures variable-key indexing as the form that stops
        # type-checking against a TypedDict. `dict(src)` is the sanctioned
        # widening (C-7) and copies three keys' worth of row.
        carried: dict[str, object] = dict(src)
        for f in ("projects", "note", "kind"):
            if carried.get(f) is not None:
                g[f] = carried[f]
        out.append({k: v for k, v in g.items() if v is not None})

    # Keyed by `object` rather than `SiteId`, like the publications exporter's:
    # an emitted row's `id` is an `object` because a newly numbered grant mints
    # its own, and widening the LOOKUP is honest where re-wrapping each row's
    # id as a `SiteId` would merely assert the join rather than check it.
    order: dict[object, int] = {reference_id(g): i
                                for i, g in enumerate(ref_grants)}
    out.sort(key=lambda row: order.get(row.get("id"), 10_000))
    doc: dict[str, object] = {"schema_version": ref.get("schema_version", 1)}
    if ref.get("projects_legend") is not None:
        doc["projects_legend"] = ref.get("projects_legend")
    doc["grants"] = out

    banner = ("# GENERATED from the records in _dev/scholarly-profile/profiles/<id>/grants/\n"
              "# by generator/export/site_funding.py. Hand edits will be overwritten.\n"
              "# Amounts are deliberately NOT published here; the records hold them.\n")
    a.out.write_text(banner + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=120))
    dropped = [i for i in by_id if i not in used_ids]
    print(f"  {len(out)} grants -> {a.out}  (reference had {len(ref_grants)})")
    print(f"  {len(added)} NEW to the website:")
    for x in added:
        print(f"    {x}")
    print(f"  reference grants with no record: {dropped or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
