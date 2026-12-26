"""The CV PDF the website serves must match the CV this project generates.

The website links a PDF at `files/professional/JamesDavis-CV.pdf`, and nothing
regenerated it. It sat a month out of date -- 27 November, missing a book, three
conference papers and a report -- while every other check reported success,
because every other check reads the .tex or the records and this is the only
artifact a visitor actually downloads.

What eventually noticed was OBL-RECORD-004 over in the website repo, and it
noticed by accident: it compared the PDF's entry counts against the WEBSITE's
row counts, which are a different id space and a subset, so it had been passing
on a coincidence and fired only once a retirement broke the coincidence. The
right comparison was never available there -- the CV repo is not visible from
the site checks -- but it is available here, where `CV_TEX` is an input.

WHAT IS COMPARED, AND WHY THIS SHAPE

The CV numbers its entries [B-1], [C-23], [R-11] and so on, and LaTeX generates
those labels from counters, so they cannot be read out of the .tex. They CAN be
read out of the rendered PDF, and the ingest has already parsed the .tex into
records carrying the same ids. So the comparison is per-prefix entry counts:
the PDF's labels against the records' `cv_id` prefixes.

Counts rather than titles. Matching record titles against PDF text was tried
first and rejected: LaTeX typography (curly quotes, en-dashes, math subscripts)
and layout hyphenation produced 17 false misses against a PDF rendered from the
CURRENT source. A check with 17 false positives is one nobody will keep. Counts
have none of that -- a label is `[C-23]` in every font.

Only prefixes BOTH sides own. The CV also numbers impact items (I-), grants
(G-, IG-, GK-) and other families the publication records do not model; their
absence here is not evidence of staleness.

The failure this cannot catch: an edit that changes a title or a venue without
changing any count. Staleness in practice means entries were added, which moves
a count, so this covers the shape that actually occurred -- stated plainly
rather than left as an implied guarantee.
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Any, cast

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

# [A-Z][A-Za-z]? -- the second letter may be LOWERCASE. The CV numbers patents
# Pa-N and presentations Ps-N, which `[A-Z]{1,2}` silently never matched.
LABEL = re.compile(r"\[([A-Z][A-Za-z]?)-(\d+)\]")


def _pdf_prefix_counts(pdf: pathlib.Path) -> collections.Counter[str]:
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                          capture_output=True, text=True, timeout=120).stdout
    return collections.Counter(p for p, _ in LABEL.findall(text))


def _record_prefix_counts(records_json: pathlib.Path) -> collections.Counter[str]:
    doc = cast("list[dict[str, Any]] | dict[str, Any]",
               json.loads(records_json.read_text()))
    rows = doc if isinstance(doc, list) else cast(
        "list[dict[str, Any]]", doc.get("publications", []))
    return collections.Counter(str(r.get("cv_id", "")).split("-")[0]
                               for r in rows if r.get("cv_id"))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--published", type=pathlib.Path, required=True,
                    help="the CV PDF the website serves")
    ap.add_argument("--records", type=pathlib.Path, required=True,
                    help="the parsed CV emitted by the cv ingest stage")
    a = ap.parse_args(argv)

    if not a.published.is_file():
        print(f"  {a.published} is missing -- the website links it")
        return 1
    if not a.records.is_file():
        print(f"  {a.records} is missing -- run the cv ingest first")
        return 1
    if not shutil.which("pdftotext"):
        # Surfaced, not silently skipped. A quiet pass on a check that scanned
        # nothing is indistinguishable from a real pass.
        print("  pdftotext not installed -- CANNOT verify the published CV "
              "(brew install poppler)")
        return 1

    pdf = _pdf_prefix_counts(a.published)
    rec = _record_prefix_counts(a.records)
    if not pdf:
        print(f"  no [X-N] entry labels found in {a.published} -- either it is "
              f"not the CV or the label format changed; refusing to pass on a "
              f"comparison of nothing")
        return 1

    shared = sorted(set(pdf) & set(rec))
    stale = [(p, rec[p], pdf[p]) for p in shared if rec[p] != pdf[p]]

    print(f"  published CV: {sum(pdf[p] for p in shared)} entries across "
          f"{len(shared)} prefix(es) compared against the CV source")
    if not stale:
        print("  current -- every shared prefix agrees")
        return 0

    for prefix, want, got in stale:
        direction = "MISSING" if got < want else "extra"
        print(f"  {prefix}-: the CV source has {want}, the published PDF shows "
              f"{got} ({abs(want - got)} {direction})")
    print(f"\n  the served PDF does not match the CV -- re-render it and copy "
          f"it to {a.published}. A visitor downloads this file; nothing else "
          f"checked covers it.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
