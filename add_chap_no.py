#!/usr/bin/env python3
"""
Prefix each chapter PDF with its chapter number, per order.txt:
    chap_pdfs/vandewall.pdf -> chap_pdfs/chap02_vandewall.pdf
"""
import os
from pathlib import Path

ORDER_FILE = Path(os.environ.get("ORDER_FILE", "order.txt"))
PDF_DIR = Path(os.environ.get("PDF_DIR", "chap_pdfs"))


def main():
    with ORDER_FILE.open(encoding="utf-8") as f:
        names = [line.strip() for line in f if line.strip()]

    for chapter_number, name in enumerate(names, start=1):
        old_file = PDF_DIR / f"{name}.pdf"
        new_file = PDF_DIR / f"chap{chapter_number:02d}_{name}.pdf"
        if old_file.exists():
            old_file.replace(new_file)
            print(f"Renamed: {old_file.name} -> {new_file.name}")
        elif new_file.exists():
            print(f"Already numbered: {new_file.name}")
        else:
            print(f"WARNING: {old_file.name} not found")


if __name__ == "__main__":
    main()
