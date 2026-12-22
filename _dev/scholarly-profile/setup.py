"""Check this machine can run the pipeline, and say what is missing.

Python rather than a shell script, for the same reason the rest of this
project is: a check that silently half-works is worse than one that refuses.
A shell script's `command -v foo || echo missing` keeps going and the real
failure surfaces three stages later.

It installs nothing without being asked. `--install` adds the Python
packages; the external binaries print their own install line, because
TeX Live and poppler are not things to install behind someone's back.
"""

from __future__ import annotations

import argparse
import importlib.util
import pathlib
import shutil
import subprocess
import sys

# package -> (import name, what breaks without it)
PACKAGES = {
    "pyyaml": ("yaml", "every stage: records are YAML"),
    "openpyxl": ("openpyxl", "the Purdue tiering ingest"),
}

# binary -> (how to get it, what breaks without it)
BINARIES = {
    "latexmk": ("brew install --cask mactex-no-gui", "the CV render gate"),
    "pdflatex": ("brew install --cask mactex-no-gui", "the CV render gate"),
    "pdftotext": ("brew install poppler", "the CV render gate's text compare"),
    "pdftoppm": ("brew install poppler", "the CV render gate's page compare"),
    "git": ("xcode-select --install", "the confidentiality gate"),
}

HERE = pathlib.Path(__file__).resolve().parent


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--install", action="store_true",
                    help="install the missing Python packages")
    a = ap.parse_args(argv)

    missing_pkgs: list[str] = []
    missing_bins: list[tuple[str, str]] = []

    print("  Python packages")
    for pkg, (mod, why) in PACKAGES.items():
        ok = importlib.util.find_spec(mod) is not None
        print(f"    {'ok ' if ok else 'MISSING'}  {pkg:12s} {why}")
        if not ok:
            missing_pkgs.append(pkg)

    print("\n  external tools")
    for binary, (how, why) in BINARIES.items():
        ok = shutil.which(binary) is not None
        print(f"    {'ok ' if ok else 'MISSING'}  {binary:12s} {why}")
        if not ok:
            missing_bins.append((binary, how))

    print("\n  sources")
    # Imported rather than duplicated: build.py is where the paths are
    # declared, and a second copy here would drift from it.
    sys.path.insert(0, str(HERE))
    import build as pipeline
    for label, path in (("CV", pipeline.CV_TEX), ("tenure data", pipeline.TENURE),
                        ("website data", pipeline.SITE_DATA),
                        ("tiering sheet", pipeline.TIERING_XLSX)):
        print(f"    {'ok ' if path.exists() else 'MISSING'}  {label:14s} {path}")

    if missing_pkgs and a.install:
        print(f"\n  installing {', '.join(missing_pkgs)}")
        r = subprocess.run([sys.executable, "-m", "pip", "install", *missing_pkgs])
        if r.returncode != 0:
            print("  pip failed")
            return 1
        missing_pkgs = []

    if missing_pkgs:
        print(f"\n  install the Python packages:  python3 setup.py --install")
    for binary, how in missing_bins:
        print(f"  install {binary}:  {how}")

    if missing_pkgs or missing_bins:
        return 1
    print("\n  ready -- run `python3 build.py`")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
