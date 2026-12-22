"""Prove a regenerated CV renders identically to the one it replaces.

The acceptance measure for this project is the OUTPUT, not the source: the
`.tex` is expected to change enormously when it becomes generated, while the
rendered CV must not change at all without approval.

So this never diffs `.tex`. It compiles both and compares what a reader sees,
two ways, because they catch different failures:

    text   -- `pdftotext -layout`, catches a dropped author, a wrong year,
              a venue that silently lost its acceptance rate
    pixels -- `pdftoppm` at 150dpi, catches a changed font or rule weight
              that `pdftotext` normalizes away, and LOCALIZES any finding
              to specific pages

Measured 261221 rather than assumed: dropping one coauthor from a 26-page CV
produced 6 text lines and exactly one changed page (p-07). A spacing-only
change (`itemsep=1.2pt`) produced BOTH signals, because reflowing the list
moves text across pages -- so "pixels catch what text cannot" is only true
for rendering changes that do not disturb line breaking. The two channels
overlap more than they differ; the value of the second is localization.

Byte-comparing the PDFs does not work. Two runs of the same `.tex` differ in
their creation timestamp and object ids.

THE BASELINE MUST BE A LOCAL BUILD OF THE CURRENT `.tex`, never the PDF
Overleaf produced. Comparing against Overleaf's output conflates "the
generator changed something" with "my TeX install differs from Overleaf's" --
and those need different responses. Measured 261221, a local pdflatex build of
Overleaf HEAD matched the published CV on all 26 pages except the
auto-generated date line and one entry the published PDF predates, so the
toolchains do agree; this rule is about keeping that verifiable rather than
assumed.
"""

from __future__ import annotations

import argparse
import difflib
import pathlib
import re
import shutil
import subprocess
import sys

# `\today` in the footer moves every time anything is compiled. It is the one
# difference that is never a finding, so it is removed before comparison
# rather than explained away in every report.
VOLATILE = [
    re.compile(r"Last updated:\s+\w+ \d{1,2}, \d{4}"),
]

DPI = 150


def _run(cmd: list[str],
         cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess[str]:
    # `[str]` because `text=True`: without the argument every `.stdout` and
    # `.stderr` below is read as an unknown, which is how a gate comes to
    # compare two things whose type nothing checked.
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=600)


def compile_tex(tex: pathlib.Path, out_dir: pathlib.Path) -> pathlib.Path:
    """Compile `tex` into `out_dir`, returning the PDF path."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # latexmk resolves the multi-pass dance (toc, refs, Needspace) itself.
    # -halt-on-error so a broken generated .tex fails here, loudly, rather
    # than producing a truncated PDF that the diff then reports as hundreds
    # of content findings.
    r = _run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error",
              f"-outdir={out_dir}", str(tex)], cwd=tex.parent)
    pdf = out_dir / (tex.stem + ".pdf")
    if r.returncode != 0 or not pdf.is_file():
        log = (out_dir / (tex.stem + ".log"))
        tail = log.read_text(errors="replace")[-2500:] if log.is_file() else r.stdout[-2500:]
        raise SystemExit(f"latexmk failed on {tex}:\n{tail}")
    return pdf


def normalized_text(pdf: pathlib.Path) -> str:
    r = _run(["pdftotext", "-layout", str(pdf), "-"])
    if r.returncode != 0:
        raise SystemExit(f"pdftotext failed on {pdf}: {r.stderr}")
    text = r.stdout
    for pat in VOLATILE:
        text = pat.sub("<VOLATILE>", text)
    return text


def page_images(pdf: pathlib.Path, dest: pathlib.Path) -> list[pathlib.Path]:
    dest.mkdir(parents=True, exist_ok=True)
    r = _run(["pdftoppm", "-png", "-r", str(DPI), str(pdf), str(dest / "p")])
    if r.returncode != 0:
        raise SystemExit(f"pdftoppm failed on {pdf}: {r.stderr}")
    return sorted(dest.glob("p-*.png"))


def annual_review_variant(tex: pathlib.Path, dest: pathlib.Path) -> pathlib.Path | None:
    """The same CV with `\\ifAnnualReview` switched ON, or None if absent.

    The CV declares the toggle and then sets it both ways on consecutive lines
    (`\\AnnualReviewtrue` then `\\AnnualReviewfalse`); the later assignment wins,
    so the default build renders with it OFF and the author flips it by
    commenting a line.

    Comparing only the default rendering left an entire conditional branch
    ungated, and a real defect shipped through it: the exporter stopped
    emitting venue acronyms into `\\AnnualReviewHighlight`'s second argument --
    71 of 81 lost -- and since that argument is ONLY typeset when the toggle is
    on, the text compare, the pixel compare and the page count were all
    identical. The gate passed a CV that had silently lost its venue tags.

    So: render both branches. A conditional the gate cannot see is a conditional
    that can rot.
    """
    src = tex.read_text()
    if r"\AnnualReviewfalse" not in src:
        return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Neutralise the OFF assignment rather than reordering: the file may set the
    # toggle more than once, and commenting the last one out is exactly what the
    # author does by hand.
    dest.write_text(src.replace(r"\AnnualReviewfalse",
                                r"%\AnnualReviewfalse  % flipped by cv_render_gate"))
    return dest


def capture(tex: pathlib.Path, dest: pathlib.Path) -> None:
    """Build `tex` and store its rendered form as the thing to be matched."""
    if dest.exists():
        shutil.rmtree(dest)
    pdf = compile_tex(tex, dest / "latex")
    (dest / "text.txt").write_text(normalized_text(pdf))
    page_images(pdf, dest / "pages")
    shutil.copy2(pdf, dest / "render.pdf")
    n = len(list((dest / "pages").glob("p-*.png")))
    print(f"  captured {tex.name}: {n} pages -> {dest}")

    variant = annual_review_variant(tex, dest / "annual-review" / tex.name)
    if variant is None:
        print("  no \\AnnualReviewfalse in this CV -- single-variant baseline")
        return
    vpdf = compile_tex(variant, dest / "annual-review" / "latex")
    (dest / "text-annual-review.txt").write_text(normalized_text(vpdf))
    print(f"  captured {tex.name} with \\ifAnnualReview ON")


def compare(baseline: pathlib.Path, tex: pathlib.Path, work: pathlib.Path) -> int:
    if not (baseline / "text.txt").is_file():
        raise SystemExit(f"no baseline at {baseline} -- run `capture` first")
    if work.exists():
        shutil.rmtree(work)
    pdf = compile_tex(tex, work / "latex")
    findings = 0

    want = (baseline / "text.txt").read_text().splitlines()
    got = normalized_text(pdf).splitlines()
    delta = [d for d in difflib.unified_diff(want, got, "baseline", "candidate", lineterm="", n=1)
             if d.startswith(("+", "-")) and not d.startswith(("+++", "---"))]
    if delta:
        findings += len(delta)
        print(f"  TEXT: {len(delta)} differing line(s)")
        for d in delta[:40]:
            print(f"    {d}")
        if len(delta) > 40:
            print(f"    ... and {len(delta) - 40} more")
    else:
        print("  TEXT: identical")

    base_pages = sorted((baseline / "pages").glob("p-*.png"))
    cand_pages = page_images(pdf, work / "pages")
    if len(base_pages) != len(cand_pages):
        findings += 1
        print(f"  PAGES: count changed {len(base_pages)} -> {len(cand_pages)}")
    changed = [b.name for b, c in zip(base_pages, cand_pages)
               if b.read_bytes() != c.read_bytes()]
    if changed:
        findings += len(changed)
        print(f"  PIXELS: {len(changed)} of {len(base_pages)} page(s) differ: "
              f"{', '.join(changed[:12])}")
    else:
        print(f"  PIXELS: all {len(base_pages)} pages identical")

    # The \ifAnnualReview branch. Text only -- a pixel compare of a second
    # full render doubles the gate's cost for a branch whose job is to add
    # VISIBLE TEXT (the venue acronyms), which the text compare already sees.
    want_ar = baseline / "text-annual-review.txt"
    if not want_ar.is_file():
        print("  ANNUAL REVIEW: no baseline for this branch -- re-capture to cover it")
    else:
        variant = annual_review_variant(tex, work / "annual-review" / tex.name)
        if variant is None:
            findings += 1
            print("  ANNUAL REVIEW: the toggle VANISHED from the candidate")
        else:
            vpdf = compile_tex(variant, work / "annual-review" / "latex")
            vdelta = [d for d in difflib.unified_diff(
                want_ar.read_text().splitlines(), normalized_text(vpdf).splitlines(),
                "baseline", "candidate", lineterm="", n=1)
                if d.startswith(("+", "-")) and not d.startswith(("+++", "---"))]
            if vdelta:
                findings += len(vdelta)
                print(f"  ANNUAL REVIEW: {len(vdelta)} differing line(s)")
                for d in vdelta[:20]:
                    print(f"    {d}")
                if len(vdelta) > 20:
                    print(f"    ... and {len(vdelta) - 20} more")
            else:
                print("  ANNUAL REVIEW: identical")

    print(f"\n  {'PASS -- the rendered CV is unchanged' if not findings else f'{findings} finding(s)'}")
    return 1 if findings else 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("mode", choices=["capture", "compare"])
    ap.add_argument("tex", type=pathlib.Path)
    ap.add_argument("--baseline", type=pathlib.Path,
                    default=pathlib.Path("build/cv-baseline"))
    ap.add_argument("--work", type=pathlib.Path,
                    default=pathlib.Path("build/cv-candidate"))
    a = ap.parse_args(argv)
    for tool in ("latexmk", "pdftotext", "pdftoppm"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} not on PATH (TeX: /Library/TeX/texbin, "
                             f"poppler: brew install poppler)")
    if not a.tex.is_file():
        raise SystemExit(f"no such file: {a.tex}")
    if a.mode == "capture":
        capture(a.tex.resolve(), a.baseline.resolve())
        return 0
    return compare(a.baseline.resolve(), a.tex.resolve(), a.work.resolve())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
