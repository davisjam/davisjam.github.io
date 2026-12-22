"""Extract the remaining CV record types: mentoring, talks, teaching, awards,
and impact statements.

These share one shape -- a short macro whose arguments are already fields --
so they are handled together rather than as five near-identical scripts. The
signatures below come from the `\\newcommand` bodies, several of which carry
the author's own comment naming each argument (`% Title, Year, Organization`),
which is better evidence than inferring from a sample.

Unlike publications, these have NO website counterpart to reconcile against:
the site's teaching and service pages are generated from separately authored
YAML. So this is a one-way extraction that tells the migration what the CV
holds, not a three-way comparison.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
from typing import Literal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from _schema import CvActivity   # noqa: E402  (path set above)

# What an argument can MEAN -- closed, for the same reason as
# `cv_source.CvField`: `extract` writes these names straight into a
# `CvActivity`, so a typo here would store a field nothing reads. Every member
# must be a string-valued field of `CvActivity`.
ActivityField = Literal["who", "when", "title", "year", "organization",
                        "course", "institution", "award", "detail", "degree"]

# macro -> field names, read from the \newcommand bodies and their comments.
SIGS: dict[str, list[ActivityField]] = {
    "ShortMentoringEntry": ["who", "when"],
    "FullTalkEntryRenderedShort": ["title", "year", "organization"],
    "FullTalkEntry": ["title", "year", "organization"],
    "TeachingEntry": ["course", "year", "institution"],
    "ImpactEntry": ["title", "detail"],
    "OneLineAwardEntry": ["award", "year"],
    "CurrentThesisSupervision": ["who", "degree", "when"],
}

# Which CV section each kind belongs to, for a reader who wants to find the
# original. Derived from the surrounding \NewPart heading at extraction time.
_PART = re.compile(r"\\(NewPart|NewSubPart)\{([^}]*)\}")
_HIGHLIGHT = re.compile(r"\\AnnualReviewHighlight\{([^{}]*)\}\{([^{}]*)\}")


def extract(tex: str) -> list[CvActivity]:
    import cv_source
    tex = cv_source.COMMENT.sub("", tex)

    # Where each \NewPart starts, so an entry can name the section it is in.
    parts = [(m.start(), m.group(1), cv_source.clean(m.group(2)))
             for m in _PART.finditer(tex)]

    def section_at(pos: int) -> tuple[str, str]:
        """-> (part, subpart). The SUBpart is what distinguishes an advisee
        from a committee membership: both are \\CurrentThesisSupervision under
        one "Student Advising" part, and treating them alike credited two of
        James's committee students as his own advisees."""
        part = sub = ""
        for start, kind, label in parts:
            if start >= pos:
                break
            if kind == "NewPart":
                part, sub = label, ""
            else:
                sub = label
        return part, sub

    out: list[CvActivity] = []
    # These macros are used DIRECTLY in the document body, not inside
    # enumerate lists -- unlike publications and grants. Requiring a leading
    # \item found 13 of ~100 records and reported a clean run; only the
    # Impact entries happen to sit in a list.
    pat = re.compile(r"\\(" + "|".join(sorted(SIGS, key=len, reverse=True)) + r")\b")
    for m in pat.finditer(tex):
        kind = m.group(1)
        if tex[max(0, m.start() - 12):m.start()].rstrip().endswith("newcommand{"):
            continue                       # the macro's own definition
        got = cv_source.args_at(tex, m.end(), len(SIGS[kind]))
        if got is None:
            continue
        args, _ = got
        part, sub = section_at(m.start())
        rec: CvActivity = {"kind": kind, "section": part, "subsection": sub}
        for field, val in zip(SIGS[kind], args):
            # \AnnualReviewHighlight{2023}{S23} wraps a year and the label to
            # display. Generic cleaning strips the macro and both braces and
            # concatenates the arguments, so a teaching entry came out as
            # "2023S23". Keep the label; the year is recoverable from it.
            val = _HIGHLIGHT.sub(r"\2", val)
            cleaned = cv_source.clean(val)
            if cleaned:
                rec[field] = cleaned
        out.append(rec)

    # The CV renders several lists more than once behind \ifAnnualReview and
    # \ifLongBiosketch, so the same entry is parsed from each copy. Dedupe on
    # the whole record, which is what distinguishes a duplicate rendering from
    # two genuinely similar entries (two talks of the same title in different
    # years differ in `year`).
    seen: set[str] = set()
    unique: list[CvActivity] = []
    for r in out:
        k = json.dumps(r, sort_keys=True)
        if k in seen:
            continue
        seen.add(k)
        unique.append(r)
    return unique


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("tex", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path,
                    default=pathlib.Path("build/cv-activities.json"))
    a = ap.parse_args(argv)
    sys.path.insert(0, str(pathlib.Path(__file__).parent))

    recs = extract(a.tex.read_text())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(recs, indent=1, ensure_ascii=False))

    by_kind = collections.Counter(r.get("kind", "") for r in recs)
    print(f"  {len(recs)} records from {a.tex.name}")
    for k, n in by_kind.most_common():
        print(f"    {k:30s} {n:4d}")
    by_section = collections.Counter(r.get("section", "") for r in recs
                                     if r.get("section"))
    print(f"  across {len(by_section)} CV section(s):")
    for s, n in by_section.most_common(8):
        print(f"    {s[:52]:54s} {n:4d}")
    years = [int(y) for r in recs if (y := re.search(r"\b(20\d{2})\b", r.get("year", "")))
             and (y := y.group(1))]
    if years:
        print(f"  years {min(years)}..{max(years)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
