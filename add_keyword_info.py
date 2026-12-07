#!/usr/bin/env python3
"""
Assemble every chapter's keywords into one file for the publisher.

Reads the chapter order from order.txt (one author key per line) and the
keywords from keywords/<key>.md, and writes lines of the form
    chap02_vandewall: keyword, keyword, ...
to submission/keywords.txt.  A chapter with no keywords file is reported
and skipped rather than aborting the build, except for the chapters named
in $KWORD_OPTIONAL (comma-separated; default "intro"), which need none.
"""
import os
import sys
from pathlib import Path

ORDER_FILE = Path(os.environ.get("ORDER_FILE", "order.txt"))
KWORD_DIR = Path(os.environ.get("KWORD_DIR", "keywords"))
PUB_DIR = Path(os.environ.get("PUB_DIR", "submission"))
OPTIONAL = {n.strip() for n in
            os.environ.get("KWORD_OPTIONAL", "intro").split(",") if n.strip()}


def read_order(order_file):
    with order_file.open(encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def read_keywords(path):
    with path.open(encoding="utf-8") as f:
        return " ".join(line.strip() for line in f if line.strip())


def main():
    PUB_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PUB_DIR / "keywords.txt"
    missing = []
    with out_path.open("w", encoding="utf-8") as out:
        for chap_no, name in enumerate(read_order(ORDER_FILE), start=1):
            kw_path = KWORD_DIR / f"{name}.md"
            if not kw_path.exists():
                if name not in OPTIONAL:
                    missing.append(name)
                continue
            out.write(f"chap{chap_no:02d}_{name}: {read_keywords(kw_path)}\n")
    print(f"Wrote {out_path}")
    for name in missing:
        print(f"WARNING: no keywords file for {name}", file=sys.stderr)


if __name__ == "__main__":
    main()
