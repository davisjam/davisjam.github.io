"""Extract structured publication records from the hand-written CV `.tex`.

The CV is the richest of the three sources and the only one that encodes
AUTHOR ROLES. Its entries are macro calls whose arguments are already fields:

    \\PeerReviewedConferenceEntry{title}{authors}{venue}{year}{rate}{ratio}{pages}

and inside the author argument, `\\ul{...}` marks a research mentee and
`\\textbf{...}` marks Davis. The website stores the same author list as one
flat string with the roles thrown away, so this direction -- CV to records --
is the only one that does not lose information.

Parsing is brace-matched, not regex: arguments nest (`\\ul{P.C. Amusuo}`,
`\\AnnualReviewHighlight{2026}{CCS'26}`), and a regex that stops at the first
`}` silently truncates every entry with a marked-up author. That failure is
quiet and would look like a clean run.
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
from _schema import Author, CvId, CvRecord, Year   # noqa: E402  (path set above)

# What a positional argument can MEAN. A closed vocabulary rather than `str`
# because `_parse_block` writes these names straight into a `CvRecord`: a typo
# here -- `acceptance_ration` -- would store a field no consumer reads and
# still report a clean parse, which is the defect class `_schema` exists for.
# Every member must be a string-valued field of `CvRecord`; `authors` and
# `year` are handled by their own branches and are typed there.
CvField = Literal[
    "title", "authors", "venue", "year", "acceptance_rate", "acceptance_ratio",
    "pages", "award", "patent_status", "editors", "book_title", "publisher",
    "note", "url",
]

# Macro -> the meaning of each positional argument, read from the \newcommand
# bodies rather than guessed. `None` marks an argument we do not store.
#
# BookEntry AND BookChapterEntry PUT AUTHORS FIRST AND TITLE THIRD, unlike
# every other macro here. Assuming one uniform order would silently swap the
# title and author list on exactly those records and still look like a clean
# parse -- which is why each signature below was pinned against a real entry.
SIGNATURES: dict[str, list[CvField | None]] = {
    "PeerReviewedConferenceEntry":
        ["title", "authors", "venue", "year", "acceptance_rate", "acceptance_ratio", "pages"],
    "PeerReviewedConferenceEntryNoAcceptanceStats":
        ["title", "authors", "venue", "year", "acceptance_rate", "acceptance_ratio", "pages"],
    "AwardPeerReviewedConferenceEntry":
        ["title", "authors", "venue", "year", "acceptance_rate", "acceptance_ratio", "pages", "award"],
    # The macro NAMES #4 a volume -- its body renders "#3, #4 (#5)" -- but in
    # practice the CV puts the YEAR there: "{Empirical Software
    # Engineering}{2026}{\\AnnualReviewHighlight{2026}{EMSE'26}}{44}". Mapping
    # it to `volume` put 2026 in the volume field of every journal record.
    # The real volume numbers live on the website; #5 already yields the year.
    "PeerReviewedJournalEntry":
        ["title", "authors", "venue", None, "year", "pages"],
    "PeerReviewedMagazineEntry":
        ["title", "authors", "venue", None, "year", "pages"],
    "TechReportPublicationEntry":
        ["title", "authors", "venue", "year"],
    "ShortPeerReviewedPublicationEntry":
        ["title", "authors", "venue", "year"],
    "ShortAwardPeerReviewedPublicationEntry":
        ["title", "authors", "venue", "year", "award"],
    "ShortAwardSRCPeerReviewedPublicationEntry":
        ["title", "authors", "venue", "year"],
    "PatentEntry":
        ["title", "authors", "patent_status"],
    # authors first, title third -- see the warning above
    "BookEntry":
        ["authors", "year", "title", "pages", "note", "url"],
    "BookChapterEntry":
        ["authors", "year", "title", "editors", "book_title", "publisher", "pages", "note"],
}

# An unescaped `%` comments out the rest of the line. The CV keeps retired
# entries commented in place: the R section has 16 live entries and 3
# commented ones. Parsing without stripping comments ingests all 19 and
# reports a clean run, which is how a deleted paper comes back to life.
COMMENT = re.compile(r"(?<!\\)%.*$", re.MULTILINE)

# Each publication section is an auto-numbered list, so an item's POSITION is
# its CV number: the first [C-N] item is C-1. That is both the record's type
# and the join key to the existing website records.
_SECTION = re.compile(r"\\begin\{enumerate\}\[label=\{\[([A-Za-z]+)-\\arabic\*\]\}\]")


def args_at(text: str, i: int, n: int) -> tuple[list[str], int] | None:
    """Read `n` brace-delimited arguments starting at `i`. Returns None if the
    text does not actually have them (a macro used in a different arity)."""
    out: list[str] = []
    for _ in range(n):
        while i < len(text) and text[i] in " \t\n":
            i += 1
        if i >= len(text) or text[i] != "{":
            return None
        depth, start = 0, i
        while i < len(text):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            elif text[i] == "\\":
                i += 1          # an escaped brace is not a delimiter
            i += 1
        if depth != 0:
            return None
        out.append(text[start + 1:i])
        i += 1
    return out, i


# Author roles, as the CV already encodes them. Presence-tests only -- the
# UNWRAPPING is brace-matched below, because an accented name nests braces
# (`\ul{B. \c{C}akar}` for Çakar) and `[^{}]*` cannot span it. With a regex
# unwrap that author's name came through as the literal string
# "\ul{B. \c{C}akar}", which is a plausible-looking value, not a crash.
_UL = re.compile(r"\\ul\s*\{")
_BF = re.compile(r"\\textbf\s*\{")


def _unwrap(s: str, name: str) -> str:
    """Replace every `\\name{...}` with its balanced contents."""
    pat = re.compile(r"\\" + name + r"\s*\{")
    while True:
        m = pat.search(s)
        if not m:
            return s
        i, depth = m.end() - 1, 0
        while i < len(s):
            if s[i] == "{":
                depth += 1
            elif s[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        if depth != 0:
            return s                      # unbalanced; leave it visible
        s = s[:m.start()] + s[m.end():i] + s[i + 1:]

# LaTeX accents, as combining marks. Written generally rather than as a list
# of the names that happen to appear today: the first version special-cased
# `\c{c}` and left `\c{C}` (Çakar), `\'{e}` (Méndez) and `{\"u}` (Tüzün,
# Strüber) as literal backslashes inside 16 author names.
_ACCENT = {"'": "\u0301", "`": "\u0300", '"': "\u0308", "^": "\u0302",
           "~": "\u0303", "c": "\u0327", "=": "\u0304", ".": "\u0307",
           "v": "\u030c", "u": "\u0306", "H": "\u030b", "k": "\u0328"}
# Both spellings LaTeX allows: \c{C} and {\"u}.
_ACC_RE = re.compile(r"\{?\\([\"'`^~=.cvuHk])\s*\{?([A-Za-z])\}?\}?")
_TEX = [(re.compile(r"---"), "\u2014"), (re.compile(r"(?<=\d)--(?=\d)"), "\u2013"),
        (re.compile(r"``([^`']*)''"), "\u201c\\1\u201d"),
        (re.compile(r"`([^`']*)'"), "\u2018\\1\u2019"),
        (re.compile(r"\\([&#%$_])"), r"\1"), (re.compile(r"~"), " "),
        (re.compile(r"\\\$"), "$"), (re.compile(r"\$_\{?([A-Za-z]+)\}?\$"), r"\1"),
        (re.compile(r"\\[a-zA-Z]+\s*"), ""), (re.compile(r"[{}]"), "")]


def highlight_display(s: str) -> str:
    r"""The DISPLAYED half of `\AnnualReviewHighlight{year}{text}`.

    The macro always typesets its SECOND argument; the first only selects
    whether to highlight. `clean()` strips macro names and braces indifferently,
    so it CONCATENATES the two -- `{2023}{2023}` became the 8-digit run
    "20232023", which `\b(\d{4})\b` cannot match at all. Four grants lost
    their start_year that way, and the multi-year ones only survived by luck:
    "{2025}{2025--2028}" cleaned to "20252025-2028", where the period regex
    happened to find the right pair because the glued prefix repeats the year.

    Second site for this knowledge -- the publication ingest already reads the
    inner arguments for venue tags -- so it lives here, where both can reach it.
    """
    out: list[str] = []
    i = 0
    needle = r"\AnnualReviewHighlight"
    while i < len(s):
        j = s.find(needle, i)
        if j < 0:
            out.append(s[i:]); break
        out.append(s[i:j])
        k = j + len(needle)
        args: list[str] = []
        while k < len(s) and s[k] == "{" and len(args) < 2:
            d, m = 0, k
            while m < len(s):
                if s[m] == "{":
                    d += 1
                elif s[m] == "}":
                    d -= 1
                    if d == 0:
                        break
                m += 1
            args.append(s[k + 1:m]); k = m + 1
        # Keep the second argument; drop the selector year that is never shown.
        out.append(args[1] if len(args) > 1 else (args[0] if args else ""))
        i = k
    return "".join(out)


def clean(s: str) -> str:
    import unicodedata
    s = _ACC_RE.sub(lambda m: unicodedata.normalize("NFC", m.group(2) + _ACCENT[m.group(1)]), s)
    for pat, rep in _TEX:
        s = pat.sub(rep, s)
    return " ".join(s.split())


def parse_authors(arg: str) -> list[Author]:
    """Ordered authors, each with the role the CV marks it with."""
    # Split on top-level commas AND on a top-level " and ". Splitting on
    # commas alone leaves a two-author paper as ONE author named
    # "A. Rozema and J.C. Davis" -- which also made the whole string test as
    # `self`, because it contains the \textbf. Eleven papers were affected.
    # Markup is stripped after splitting so `\ul{A}, \ul{B}` does not merge.
    parts: list[str] = []
    depth, cur, i = 0, "", 0
    while i < len(arg):
        ch = arg[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if depth == 0 and ch == ",":
            parts.append(cur)
            cur = ""
        elif depth == 0 and arg.startswith(" and ", i):
            parts.append(cur)
            cur = ""
            i += 5
            continue
        else:
            cur += ch
        i += 1
    parts.append(cur)

    authors: list[Author] = []
    for raw in parts:
        raw = raw.strip()
        if not raw:
            continue
        raw = re.sub(r"^\s*and\s+", "", raw)
        is_self = bool(_BF.search(raw))
        is_mentee = bool(_UL.search(raw))
        name = _unwrap(_unwrap(raw, "textbf"), "ul")
        # A LONE trailing asterisk marks equal contribution, not emphasis.
        equal = name.rstrip().endswith("*")
        name = clean(name.rstrip().rstrip("*"))
        if not name:
            continue
        a: Author = {"name": name}
        if is_self:
            a["role"] = "self"
        elif is_mentee:
            a["role"] = "mentee"
        if equal:
            a["equal_contribution"] = True
        authors.append(a)
    return authors


def _parse_block(body: str, prefix: str) -> list[CvRecord]:
    records: list[CvRecord] = []
    macro = re.compile(r"\\item\s*\\(" +
                       "|".join(sorted(SIGNATURES, key=len, reverse=True)) + r")\b")
    for m in macro.finditer(body):
        sig = SIGNATURES[m.group(1)]
        got = args_at(body, m.end(), len(sig))
        if got is None:
            continue
        args, _ = got
        # Position in the list IS the CV's number for this work.
        rec: CvRecord = {"macro": m.group(1),
                         "cv_id": CvId(f"{prefix}-{len(records) + 1}"),
                         "cv_section": prefix}
        for field, val in zip(sig, args):
            if field is None or val.strip() == "":
                continue
            if field == "authors":
                rec["authors"] = parse_authors(val)
            elif field == "year":
                # Recent entries: \AnnualReviewHighlight{2026}{CCS'26}.
                # Older ones carry ONLY the short tag -- {ICSE'22} -- with no
                # four-digit year anywhere, so 38 of 139 records (27%) parsed
                # with year=None until the tag was read as a fallback.
                inner = re.findall(r"\{([^{}]*)\}", val)
                cands = [val] + inner
                nums = [x for x in cands if re.fullmatch(r"\d{4}", x.strip())]
                # Tags come from the INNER arguments only. `cands[0]` is the
                # raw argument -- the whole `\AnnualReviewHighlight{2026}{CCS'26}`
                # -- which is not a 4-digit year, so it sorted into tags first
                # and cleaned to "2026CCS'26". That year then leaked into 57 of
                # 88 venue registry keys as `2026ccs`.
                # Two forms, and both matter. The macro form
                # \AnnualReviewHighlight{2026}{CCS'26} carries the tag in an
                # INNER argument -- taking the raw argument there cleaned to
                # "2026CCS'26" and leaked the year into 57 venue keys. The bare
                # form is just {ICSE'22} with no inner braces at all, and
                # restricting to inner arguments lost the year on 26 records,
                # since the apostrophe-form tag IS the only year they carry.
                src = inner if inner else [val]
                tags = [x for x in src if x.strip()
                        and not re.fullmatch(r"\d{4}", x.strip())]
                if nums:
                    rec["year"] = Year(int(nums[0]))
                elif tags:
                    m2 = re.search(r"['’](\d{2})\b", tags[0])
                    if m2:
                        n = int(m2.group(1))
                        # No publications before 1990; '22 is 2022, '99 is 1999.
                        rec["year"] = Year(1900 + n if n >= 90 else 2000 + n)
                if tags:
                    rec["venue_short"] = clean(tags[0])
            else:
                rec[field] = clean(val)
        if "title" in rec:
            records.append(rec)
    return records


def parse(tex: str) -> list[CvRecord]:
    tex = COMMENT.sub("", tex)
    out: list[CvRecord] = []
    for m in _SECTION.finditer(tex):
        prefix = m.group(1)
        if prefix in ("G", "IG", "GK"):      # grants, not publications
            continue
        end = tex.find(r"\end{enumerate}", m.end())
        out += _parse_block(tex[m.end():end], prefix)
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("tex", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path)
    a = ap.parse_args(argv)
    recs = parse(a.tex.read_text())

    by_macro = collections.Counter(r.get("cv_section", "") for r in recs)
    roles = collections.Counter(x.get("role", "collaborator")
                                for r in recs for x in r.get("authors", []))
    print(f"  parsed {len(recs)} entries from {a.tex.name}")
    for k, n in by_macro.most_common():
        print(f"    {k:46s} {n:4d}")
    print(f"  authors: {sum(len(r.get('authors', [])) for r in recs)} "
          f"({roles['self']} self, {roles['mentee']} mentee, {roles['collaborator']} collaborator)")
    noauth = [r.get("title", "")[:50] for r in recs if not r.get("authors")]
    if noauth:
        print(f"  WARNING {len(noauth)} entries parsed with NO authors: {noauth[:3]}")
    noself = [r.get("title", "")[:46] for r in recs
              if not any(x.get("role") == "self" for x in r.get("authors", []))]
    if noself:
        print(f"  WARNING {len(noself)} entries do not list Davis: {noself[:3]}")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(recs, indent=1, ensure_ascii=False))
        print(f"  wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
