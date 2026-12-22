"""Prove a regenerated site page renders what the one it replaces rendered.

Same principle as the CV gate: the acceptance measure is the OUTPUT. The
generators will be rewritten against the new schema, so their source changes
entirely while the published pages must not.

The one allowed difference is LIST ORDER -- "the website does not change at
all except possibly re-ordering of a list". So a markdown list is compared as
a SET of items, and everything outside a list is compared as an exact
sequence. That makes the allowance explicit and bounded: a reordered
publication list passes, a publication that gained or lost an author does not.

A reorder is still REPORTED, just not failed. Silence about it would hide a
sort key quietly changing under the page.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import pathlib
import re
import sys
import unicodedata
from typing import Literal, NamedTuple

# A generated page declares itself; the banner is also what keeps a
# hand-maintained page from being silently adopted into the gate.
BANNER = re.compile(r"GENERATED", re.I)
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")


class LineBlock(NamedTuple):
    """One line outside any list. Compared as an exact string."""
    text: str
    kind: Literal["line"] = "line"


class ListBlock(NamedTuple):
    """One markdown list. Compared as a SET -- see the module docstring."""
    items: list[str]
    kind: Literal["list"] = "list"


# The two differ in how they are COMPARED, which is the whole subject of this
# file, so they are two types rather than one with a mode flag. `kind`
# discriminates the union, which is what lets the line branch below read
# `.text` and the list branch `.items` without either being an `object`.
Block = LineBlock | ListBlock


def split_blocks(text: str) -> list[Block]:
    """-> [ListBlock(items) | LineBlock(text)] preserving document order.

    A list ITEM includes its continuation lines. The publications page writes
    each entry as `1. *Title*.` followed by indented author and venue lines,
    so treating continuations as standalone lines made a pure reorder look
    like ten content changes -- the items swapped cleanly but their
    continuations were then compared position by position. The injection test
    is what surfaced that; the reorder allowance did not work before it.
    """
    out: list[Block] = []
    items: list[str] = []
    cur: list[str] | None = None

    def flush_item() -> None:
        nonlocal cur
        if cur is not None:
            items.append(" ".join(" ".join(cur).split()))
            cur = None

    def flush_list() -> None:
        nonlocal items
        flush_item()
        if items:
            out.append(ListBlock(items))
            items = []

    for line in text.splitlines():
        if LIST_ITEM.match(line):
            flush_item()
            cur = [line]
        elif cur is not None and (line.startswith((" ", "\t")) or not line.strip()):
            # Indented or blank: still part of this item. A blank line inside
            # a list is a loose-list separator, not the end of the list.
            cur.append(line)
        else:
            flush_list()
            out.append(LineBlock(" ".join(line.split())))
    flush_list()
    return out


def compare_text(want: str, got: str) -> tuple[list[str], list[str]]:
    """-> (findings, reorders).

    Compared in NFC. The site's YAML stores accented names DECOMPOSED --
    `C` plus U+0327 for Cakar's cedilla -- while the CV extractor emits
    composed U+00C7. The two are canonically equivalent and render
    identically; only the bytes differ, on 27 publication entries. Comparing
    raw bytes would report a faithful re-render as 27 content changes and
    make the migration look like it had rewritten half the page.
    """
    want = unicodedata.normalize("NFC", want)
    got = unicodedata.normalize("NFC", got)
    wb, gb = split_blocks(want), split_blocks(got)
    findings: list[str] = []
    reorders: list[str] = []

    if len(wb) != len(gb):
        # Structure changed; fall back to a plain line diff, which localizes
        # better than a block-count mismatch would.
        delta = [d for d in difflib.unified_diff(want.splitlines(), got.splitlines(),
                                                 lineterm="", n=0)
                 if d.startswith(("+", "-")) and not d.startswith(("+++", "---"))]
        return [f"structure changed ({len(wb)} blocks -> {len(gb)}); "
                f"{len(delta)} differing line(s)"] + delta[:20], []

    for i, (w, g) in enumerate(zip(wb, gb)):
        if w.kind != g.kind:
            findings.append(f"block {i}: {w.kind} became {g.kind}")
        elif isinstance(w, LineBlock) and isinstance(g, LineBlock):
            if w.text != g.text:
                findings.append(f"line changed:\n      - {w.text[:100]}"
                                f"\n      + {g.text[:100]}")
        elif isinstance(w, ListBlock) and isinstance(g, ListBlock):
            lost, gained = set(w.items) - set(g.items), set(g.items) - set(w.items)
            if lost or gained:
                for x in sorted(lost)[:4]:
                    findings.append(f"list item LOST:   {x[:96]}")
                for x in sorted(gained)[:4]:
                    findings.append(f"list item GAINED: {x[:96]}")
            elif w.items != g.items:
                # Same items, different order: allowed, but say so.
                reorders.append(f"list of {len(w.items)} item(s) reordered")
    return findings, reorders


def pages(site: pathlib.Path) -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    for p in list(site.glob("*.md")) + list((site / "_pages").glob("*.md")):
        try:
            if BANNER.search(p.read_text(errors="replace")[:4000]):
                found.append(p)
        except OSError:
            continue
    return sorted(found)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("mode", choices=["capture", "compare"])
    ap.add_argument("--site", type=pathlib.Path, required=True)
    ap.add_argument("--baseline", type=pathlib.Path,
                    default=pathlib.Path("build/site-baseline.json"))
    a = ap.parse_args(argv)

    found = pages(a.site.resolve())
    if not found:
        raise SystemExit(f"no generated pages found under {a.site} -- a gate "
                         f"that scans nothing always passes")

    if a.mode == "capture":
        # `{page path: rendered text}` and nothing more -- this file is both
        # the only producer and the only consumer of the baseline, so the
        # shape is knowable here rather than `Any`
        # (docs/type-system-design.md §3).
        snap: dict[str, str] = {
            str(p.relative_to(a.site.resolve())): p.read_text() for p in found}
        a.baseline.parent.mkdir(parents=True, exist_ok=True)
        a.baseline.write_text(json.dumps(snap, indent=1, ensure_ascii=False))
        print(f"  captured {len(snap)} generated page(s) -> {a.baseline}")
        for k, v in sorted(snap.items()):
            print(f"    {k:42s} {len(v.splitlines()):5d} lines  "
                  f"{hashlib.sha256(v.encode()).hexdigest()[:8]}")
        return 0

    if not a.baseline.is_file():
        raise SystemExit(f"no baseline at {a.baseline} -- run `capture` first")
    snap = json.loads(a.baseline.read_text())
    live = {str(p.relative_to(a.site.resolve())): p.read_text() for p in found}

    total, reordered = 0, 0
    for name in sorted(set(snap) | set(live)):
        if name not in live:
            print(f"  {name}: PAGE DISAPPEARED")
            total += 1
            continue
        if name not in snap:
            print(f"  {name}: new page (not in baseline)")
            continue
        findings, reorders = compare_text(snap[name], live[name])
        total += len(findings)
        reordered += len(reorders)
        status = "identical" if not findings and not reorders else (
            f"{len(findings)} finding(s)" + (f", {len(reorders)} reorder(s)" if reorders else ""))
        print(f"  {name:42s} {status}")
        for f in findings[:6]:
            print(f"      {f}")
        for r in reorders[:3]:
            print(f"      ALLOWED: {r}")

    print(f"\n  {'PASS -- every generated page renders the same content'if not total else f'{total} finding(s)'}"
          + (f" ({reordered} allowed reorder(s))" if reordered else ""))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
