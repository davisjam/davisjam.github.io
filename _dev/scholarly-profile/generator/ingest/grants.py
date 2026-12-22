"""Extract grant records from the CV and reconcile them against the other two
sources.

The CV packs four facts into one macro argument:

    \\GrantEntry{NSF #2526621: Collaborative Research: SaTC 2.0: ...}
               {PI}{US National Science Foundation}
               {\\AnnualReviewHighlight{2026}{2026--2030}. $410,000.}

so the sponsor prefix and award number live inside the title string, and the
period and dollar amount live inside the fourth. Splitting them out is the
point: an award number that exists only inside a title cannot be linked to
the sponsor's public notice, which is why the website had to re-derive NSF
URLs separately.

The three sources disagree in shape, not only in content:
    CV                    one list, role as a field
    funding.yaml          website records, with project tags
    non-scholar-work.yaml PI / co-PI / gifts / internal as SEPARATE lists

so a grant's role is a field in two of them and a list membership in the
third. Reconciliation reports per-source presence rather than merging.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import (CvGrant, Year,   # noqa: E402  (path set above)
                     load_mapping, load_site_reference)

# "NSF #2526621: Collaborative Research: ..." -- sponsor acronym, award
# number, then the real title. The colon after the number is the separator;
# later colons belong to the title and must survive.
_PREFIX = re.compile(r"^\s*([A-Za-z][A-Za-z0-9/&.\- ]{1,24}?)\s*"
                     r"(?:\#|No\.?\s*)\s*([A-Za-z0-9\-]+)\s*:\s*(.+)$", re.S)
_AMOUNT = re.compile(r"\$\s*([\d,]+(?:\.\d+)?)")
_PERIOD = re.compile(r"(\d{4})\s*(?:--|–|-|to)\s*(\d{4})")
_YEAR = re.compile(r"\b(\d{4})\b")


def parse_grant(title: str, role: str, sponsor: str, when: str) -> CvGrant:
    rec: CvGrant = {"role": " ".join(role.split()),
                    "sponsor": " ".join(sponsor.split())}
    m = _PREFIX.match(title)
    if m:
        rec["sponsor_short"] = m.group(1).strip()
        rec["number"] = m.group(2).strip()
        rec["title"] = " ".join(m.group(3).split())
    else:
        # A sponsor prefix without an award number -- "Rolls Royce: Securing
        # Software...". The website stores the title WITHOUT it, so leaving it
        # on made 10 grants look like they had no website counterpart.
        # Only stripped when the prefix actually names the sponsor, so a
        # title that merely contains a colon is left alone.
        head, sep, tail = title.partition(":")
        sponsor_words = set(re.findall(r"[a-z]+", rec.get("sponsor", "").lower()))
        if sep and tail.strip() and len(head) < 32 and \
                set(re.findall(r"[a-z]+", head.lower())) & sponsor_words:
            rec["sponsor_short"] = head.strip()
            rec["title"] = " ".join(tail.split())
        else:
            rec["title"] = " ".join(title.split())
    a = _AMOUNT.search(when)
    if a:
        rec["amount_usd"] = int(float(a.group(1).replace(",", "")))
    p = _PERIOD.search(when)
    if p:
        rec["start_year"], rec["end_year"] = Year(int(p.group(1))), Year(int(p.group(2)))
    elif (y := _YEAR.search(when)):
        rec["start_year"] = Year(int(y.group(1)))
    return rec


# The CV has THREE grant macros, not one, and the two that matter carry the
# money split that nothing else records. `\item {\Macro` (brace-wrapped) is
# also used, and 20 of the 26 \GrantEntry uses are commented out -- matching
# only `\item \GrantEntry` found 2 live grants out of ~45.
GRANT_SIGS: dict[str, list[str]] = {
    # title, role, sponsor, period, total, my share, other personnel
    "SingleInstitutionGrant": ["title", "role", "sponsor", "when",
                               "total_usd", "my_share_usd", "personnel"],
    # title, role, sponsor, period, total, Purdue share, my share, personnel
    "MultiInstitutionGrant": ["title", "role", "sponsor", "when", "total_usd",
                              "institution_share_usd", "my_share_usd", "personnel"],
    "GrantEntry": ["title", "role", "sponsor", "when"],
}


def _money(v: str) -> int | None:
    m = re.search(r"([\d,]+)", v or "")
    return int(m.group(1).replace(",", "")) if m else None


def from_cv(tex: str, section_of: dict[int, str] | None = None) -> list[CvGrant]:
    import cv_source
    tex = cv_source.COMMENT.sub("", tex)
    out: list[CvGrant] = []
    pat = re.compile(r"\\item\s*\{?\s*\\(" + "|".join(GRANT_SIGS) + r")\b")
    for m in pat.finditer(tex):
        sig = GRANT_SIGS[m.group(1)]
        got = cv_source.args_at(tex, m.end(), len(sig))
        if got is None:
            continue
        args, _ = got
        # The loose SOURCE of the copy loop below -- see
        # `docs/type-system-design.md` C-4. Keyed by signature name, all values
        # raw TeX.
        raw = dict(zip(sig, args))
        # Every field goes through _clean, not just the title. The SPONSOR
        # was passed raw, so "OpenAI --- Cybersecurity Grant Program" kept
        # LaTeX's triple-dash all the way into the website's funders rail --
        # and missed its display-name mapping, because the key no longer
        # matched what the map expected.
        rec = parse_grant(cv_source.clean(raw["title"]), cv_source.clean(raw["role"]),
                          cv_source.clean(raw["sponsor"]), cv_source.clean(cv_source.highlight_display(raw.get("when", ""))))
        rec["macro"] = m.group(1)
        for field in ("total_usd", "institution_share_usd", "my_share_usd"):
            if raw.get(field) and (v := _money(raw[field])) is not None:
                rec[field] = v
        if raw.get("personnel"):
            rec["personnel"] = cv_source.clean(raw["personnel"])
        out.append(rec)

    # The CV renders its grant list THREE times behind \\ifAnnualReview
    # conditionals, so every grant is parsed once per block. Dedupe on the
    # award number where there is one, else the title.
    seen: set[str] = set()
    unique: list[CvGrant] = []
    for g in out:
        k = g.get("number") or g.get("title", "").lower()
        if k in seen:
            continue
        seen.add(k)
        unique.append(g)
    return unique


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("tex", type=pathlib.Path)
    ap.add_argument("--funding", type=pathlib.Path, help="website funding.yaml")
    ap.add_argument("--non-scholar", type=pathlib.Path, help="tenure non-scholar-work.yaml")
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("build/cv-grants.json"))
    a = ap.parse_args(argv)
    sys.path.insert(0, str(pathlib.Path(__file__).parent))

    cv = from_cv(a.tex.read_text())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(cv, indent=1, ensure_ascii=False))

    numbered = [g for g in cv if g.get("number")]
    print(f"  {len(cv)} grants from {a.tex.name}   {len(numbered)} with an award number")
    print(f"  roles: {dict(collections.Counter(g.get('role', '') for g in cv))}")
    import collections as _c
    print(f"  macros: {dict(_c.Counter(g.get('macro', '') for g in cv))}")
    tot = sum(g.get("total_usd", 0) for g in cv)
    mine = sum(g.get("my_share_usd", 0) for g in cv)
    print(f"  total awarded ${tot:,}   my share ${mine:,}  "
          f"({sum(1 for g in cv if 'my_share_usd' in g)} of {len(cv)} record a share)")

    if a.funding:
        site = load_site_reference(a.funding).get("grants", [])
        # `str(...)` is not redundant with `number: str`: the file is
        # hand-edited YAML, and an UNQUOTED award number parses as an `int`,
        # which would silently stop matching the CV's string side.
        snum = {str(g.get("number", "")) for g in site if g.get("number")}
        cnum = {g.get("number", "") for g in numbered}
        print(f"\n  website funding.yaml: {len(site)} grants, {len(snum)} numbered")
        print(f"    in CV only:      {sorted(cnum - snum)}")
        print(f"    in website only: {sorted(snum - cnum)}")
    if a.non_scholar:
        # Another repo's schema -- `dict[str, Any]` by decision, not omission;
        # see `docs/type-system-design.md` §2.
        ns = load_mapping(a.non_scholar)
        buckets = {k: len(ns.get(k) or []) for k in
                   ("grants_as_pi", "grants_as_co_pi", "gifts", "internal_grants")}
        print(f"\n  tenure non-scholar-work.yaml: {buckets}  "
              f"total {sum(buckets.values())}")
        print(f"    role is a LIST MEMBERSHIP there and a FIELD in the CV; "
              f"the schema makes it a field.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
