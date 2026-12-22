"""Join the three sources that each hold part of the publication truth.

    CV `.tex`          139 records   author ROLES, acceptance rates, page counts
    website YAML       142 records   paper URLs, slide decks, links, programme notes
    tenure `.bib`      120 records   12 works the other two do not have at all

Measured, not assumed: the bib carries NO DOIs -- zero `doi` fields across
120 entries. Its fields are year, title, author, booktitle, pages (32),
journal, publisher, volume. DOI and page lookup happens at packet-build time
into a sqlite cache, so the bib is not the DOI source this reconciliation
first claimed it was.

No source is a superset of another, which is the whole argument for the
migration: today a fact added to one of them is absent from the other two
until someone retypes it.

Joined on normalized title, because it is the only field all three carry and
spell comparably. Titles are compared with punctuation, case and whitespace
removed -- subtitles after a colon are KEPT, since two papers can share a
lead phrase and dropping it would merge them.

Everything unmatched is reported, never guessed at. A title that matches in
two sources but not the third is the interesting case: it is usually a retitle
(three ICSE'27 papers were retitled on acceptance in Dec 2026) and it needs a
human to say so.
"""

from __future__ import annotations

import argparse
# fuzzy-ok: nominates near-miss pairs for a human to confirm and resolves
# no identity itself -- the report prints candidates, it never joins on them.
import difflib
import json
import pathlib
import re
import sys
from collections.abc import Mapping

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (NormTitle, ReconcileNearMiss,   # noqa: E402  (path set above)
                     ReconcileReport, ReconcileWork, load_cv_records,
                     load_site_reference)
from _titles import norm_title            # noqa: E402  (path set above)

# One record from any of the three sources, for the parts of the join that do
# not care which source it came from. A CV record, a website reference row and
# a bib entry are three unrelated shapes, and `Mapping[str, object]` is their
# only honest common supertype -- `object` rather than `Any` because the two
# fields the join reads off it, `key` and `title`, are read through the
# narrowing helpers below rather than trusted.
SourceRecord = Mapping[str, object]


def load_bib(path: pathlib.Path) -> list[dict[str, str]]:
    """Minimal BibTeX reader: entry type, key, and brace-balanced fields.
    A dependency-free reader is enough here because the only fields that
    matter for the join are title, doi, pages and year.

    `dict[str, str]` rather than a record shape: the field names come out of
    the `.bib` file itself, so the key set is not knowable at author time.
    Every value is the brace-stripped source text.
    """
    text = path.read_text(errors="replace")
    out: list[dict[str, str]] = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,]+),", text):
        start = m.end()
        depth, i = 1, m.start() + len(m.group(0)) - len(m.group(0))
        i = text.index("{", m.start())
        depth, j = 0, i
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        body = text[start:j]
        rec = {"bib_type": m.group(1).lower(), "bib_key": m.group(2).strip()}
        for fm in re.finditer(r"(\w+)\s*=\s*", body):
            k = fm.group(1).lower()
            p = fm.end()
            if p < len(body) and body[p] in "{\"":
                close = "}" if body[p] == "{" else '"'
                d, q = 0, p
                while q < len(body):
                    if body[q] == "{":
                        d += 1
                    elif body[q] == "}":
                        d -= 1
                        if d == 0 and close == "}":
                            break
                    elif body[q] == close == '"' and q > p:
                        break
                    q += 1
                rec[k] = re.sub(r"\s+", " ", body[p + 1:q]).strip()
        out.append(rec)
    return out


def source_title(rec: SourceRecord, source: str) -> str:
    """The title as the source spells it, or a hard failure.

    Normalized title is the ONLY field all three sources carry and spell
    comparably, so it is the join. A record without one cannot be matched,
    counted or reported against the other two -- it would silently become its
    own distinct work and inflate every count below. So an absent title fails
    loudly here rather than joining nothing quietly; all 146 CV records and all
    142 reference rows carry one, and the bib entries are filtered on it.
    """
    title = rec.get("title")
    if not isinstance(title, str) or not title:
        raise SystemExit(f"{source}: a record carries no usable title, and "
                         f"normalized title is the only field the three "
                         f"sources join on: {rec!r}"[:400])
    return title


def join_key(rec: SourceRecord, source: str) -> NormTitle:
    """The normalized title this record joins on. The one place a `NormTitle`
    is minted here, because `_titles.norm_title` still returns a bare `str`
    (`docs/type-system-design.md` §4 wanted it to return `NormTitle`; no
    dispatch owns `_titles.py`)."""
    return NormTitle(norm_title(source_title(rec, source)))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--cv-records", type=pathlib.Path, default=pathlib.Path("build/cv-records.json"))
    ap.add_argument("--site-yaml", type=pathlib.Path, required=True)
    ap.add_argument("--bib", type=pathlib.Path, required=True)
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("build/reconcile.json"))
    a = ap.parse_args(argv)

    cv = load_cv_records(a.cv_records)
    ref = load_site_reference(a.site_yaml)
    if "publications" not in ref:
        raise SystemExit(f"{a.site_yaml}: no `publications:` list -- there is "
                         f"nothing to reconcile the CV and the bib against")
    site = ref["publications"]
    bib = load_bib(a.bib)

    idx: dict[str, dict[NormTitle, SourceRecord]] = {
        "cv": {join_key(r, "CV"): r for r in cv},
        "site": {join_key(r, "site"): r for r in site},
        "bib": {join_key(r, "bib"): r for r in bib if r.get("title")},
    }
    print(f"  CV {len(cv)} records ({len(idx['cv'])} distinct titles)   "
          f"site {len(site)} ({len(idx['site'])})   bib {len(bib)} ({len(idx['bib'])})")

    allk = set(idx["cv"]) | set(idx["site"]) | set(idx["bib"])
    rows: list[ReconcileWork] = []
    counts: dict[str, int] = {}
    for k in allk:
        present = [s for s in ("cv", "site", "bib") if k in idx[s]]
        rows.append({"key": k, "in": present,
                     "title": source_title(idx[present[0]][k], present[0])})
        combo = "+".join(present)
        counts[combo] = counts.get(combo, 0) + 1
    print(f"\n  {len(allk)} distinct works across all three:")
    for combo, n in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"    {combo:16s} {n:4d}")

    # What each source uniquely supplies, which is the migration's shopping list.
    with_doi = sum(1 for r in bib if r.get("doi"))
    print(f"\n  unique contributions:")
    print(f"    bib  DOIs                 {with_doi}")
    print(f"    CV   acceptance stats     {sum(1 for r in cv if r.get('acceptance_rate'))}")
    print(f"    CV   author roles         {sum(1 for r in cv for x in r.get('authors', []) if x.get('role'))}")
    print(f"    site paper URLs           {sum(1 for r in site if r.get('paper_url'))}")
    print(f"    site slide decks          {sum(1 for r in site if r.get('slides'))}")

    only = {s: [r.get("title", "") for r in rows if r.get("in") == [s]]
            for s in ("cv", "site", "bib")}
    for s, titles in only.items():
        if titles:
            print(f"\n  in {s.upper()} ONLY ({len(titles)}):")
            for t in sorted(titles)[:10]:
                print(f"    {t[:76]}")
            if len(titles) > 10:
                print(f"    ... and {len(titles) - 10} more")

    # Near misses. This is the ONLY place fuzzy comparison is allowed, and it
    # RESOLVES NOTHING -- it nominates pairs for a human to confirm. Several
    # works that look absent from a source are really the same paper spelled
    # differently ("...A Reproduction of..." vs "...A Large-Scale Reproduction
    # of..."), and reporting those as missing would send someone hunting for a
    # paper that is already there.
    singles = [r for r in rows if len(r.get("in", [])) < 3]
    pairs: list[tuple[float, ReconcileWork, ReconcileWork]] = []
    for i, x in enumerate(singles):
        for y in singles[i + 1:]:
            if set(x.get("in", [])) & set(y.get("in", [])):
                continue
            ratio = difflib.SequenceMatcher(None, x.get("key", ""),
                                            y.get("key", "")).ratio()
            if ratio >= 0.80:
                pairs.append((round(ratio, 3), x, y))
    pairs.sort(reverse=True, key=lambda p: p[0])
    if pairs:
        print(f"\n  LIKELY THE SAME WORK, SPELLED DIFFERENTLY ({len(pairs)}) "
              f"-- confirm before treating either as missing:")
        for ratio, x, y in pairs[:12]:
            print(f"    {ratio}  {'+'.join(x.get('in', [])):9s} {x.get('title', '')[:58]}")
            print(f"           {'+'.join(y.get('in', [])):9s} {y.get('title', '')[:58]}")

    near_misses: list[ReconcileNearMiss] = [{"ratio": r, "a": x, "b": y}
                                            for r, x, y in pairs]
    report: ReconcileReport = {"works": rows, "near_misses": near_misses}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
