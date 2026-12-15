#!/usr/bin/env python3
"""
Put the chapters and consent forms where the submission needs them, the way
Springer Nature / Palgrave ask (Manuscript Guidelines, "Final Check and
Submission"):

  * each chapter as a separate file in its original format, named with
    the author's name and the chapter number:
        chapters/garrard.docx -> PUB_DIR/chapters_word/Garrard06.docx
        chapters/intro.docx   -> PUB_DIR/chapters_word/Callahan-Komolafe01.docx
  * a PDF of each chapter, "as individual PDF files only" (no combined
    manuscript PDF):
        chapters/garrard.docx -> PDF_OUT/Garrard06.pdf
    built in chap_pdfs/ and only remade when the chapter changes.  By
    default pandoc + xelatex makes them; with PDF_MAKER=word, Microsoft Word does (Mac only), so they match the .docx
    files exactly -- but Word may stop to ask for access to the folder, so
    only use it when someone is at the computer.
  * the signed consent-to-publish forms in a separate folder:
        permissions/*.pdf -> PUB_DIR/consent_forms/

With --book, it instead has pandoc make one PDF of the whole book
(BOOK_PDF, default <BOOK_NAME>.pdf) from the chapter .docx files, in order,
with a table of contents and a bookmark for each chapter.  That's for reading and review, not for the submission.

Chapter order comes from order.txt and author names from toc.md (parsed
by the shared site builder, bin/site.py, next to this script).  Run from
the top of a book repo, e.g. via `make all_chaps permissions`.

Settings (environment): ORDER_FILE, CHAP_DIR, PERM_DIR, PDF_DIR, PUB_DIR,
PDF_OUT (where the chapter PDFs for upload go; default PUB_DIR/chapters_pdf),
BOOK_NAME (default: the repo's folder name), PDF_MAKER (pandoc or word),
PDF_FONT (pandoc's main font; default Times New Roman, which has Greek),
BOOK_PDF (where --book writes the whole-book PDF).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

TOP = Path.cwd()
CHAP_DIR = Path(os.environ.get("CHAP_DIR", "chapters"))
PERM_DIR = Path(os.environ.get("PERM_DIR", "permissions"))
PDF_DIR = Path(os.environ.get("PDF_DIR", "chap_pdfs"))
PUB_DIR = Path(os.environ.get("PUB_DIR", "submission"))
BOOK_NAME = os.environ.get("BOOK_NAME", TOP.name)
CONSENT_DIR = PUB_DIR / "consent_forms"
WORD_OUT = PUB_DIR / "chapters_word"
PDF_OUT = Path(os.environ.get("PDF_OUT", PUB_DIR / "chapters_pdf"))
PDF_MAKER = os.environ.get("PDF_MAKER", "pandoc")
PDF_FONT = os.environ.get("PDF_FONT", "Times New Roman")
BOOK_PDF = Path(os.environ.get("BOOK_PDF", f"{BOOK_NAME}.pdf"))


def load_site():
    """The shared site builder, for its toc.md parser."""
    path = Path(__file__).resolve().parent / "bin" / "site.py"
    spec = importlib.util.spec_from_file_location("book_site", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.C.update(mod.load_config())      # parse_toc needs site/site.toml
    return mod


def ascii_fold(s: str) -> str:
    """'Öztürk' -> 'Ozturk', for portable file names."""
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def surname(name: str, slug: str) -> str:
    """The surname in a full name: the trailing words that spell the
    author's slug ('Ben Van de Wall', 'vandewall' -> 'Van de Wall'),
    or else the last word."""
    words = ascii_fold(name).split()
    for i in range(len(words)):
        tail = words[i:]
        if "".join(tail).lower().replace("-", "") == slug.replace("-", ""):
            return " ".join(tail)
    return words[-1]


def chapter_name(entry) -> str:
    """'Garrard06', 'Callahan-Komolafe01', 'VandeWall02': no spaces, and a
    two-digit chapter number so the files sort properly in `ls`."""
    names = "-".join(surname(n, s).replace(" ", "")
                     for n, s in entry["authors"])
    return f"{names}{int(entry['num']):02d}"


def word_to_pdf(jobs):
    """Convert [(docx, pdf)] with Microsoft Word, in one session.
    Returns False if Word isn't available or fails."""
    if sys.platform != "darwin" or not Path(
            "/Applications/Microsoft Word.app").exists():
        return False
    # Word can take minutes over a long chapter: lift AppleScript's
    # default two-minute limit on each command
    lines = ['with timeout of 600 seconds',
             'tell application "Microsoft Word"']
    for docx, pdf in jobs:
        src = str(docx.resolve()).replace('"', '\\"')
        dst = str(pdf.resolve()).replace('"', '\\"')
        lines += [
            f'  set d to open file name (POSIX file "{src}" as text) '
            f'with read only',
            f'  save as d file name (POSIX file "{dst}" as text) '
            f'file format format PDF',
            '  close d saving no',
        ]
    lines += ["end tell", "end timeout"]
    r = subprocess.run(["osascript", "-"], input="\n".join(lines),
                       text=True, capture_output=True)
    if r.returncode != 0:
        print(f"Word could not make the PDFs: {r.stderr.strip()}",
              file=sys.stderr)
        return False
    return all(pdf.exists() for _, pdf in jobs)


def pandoc_to_pdf(jobs):
    for docx, pdf in jobs:
        subprocess.run(["pandoc", str(docx), "-o", str(pdf),
                        "--pdf-engine=xelatex", "-V", f"mainfont={PDF_FONT}"],
                       check=True)


def make_pdfs(chapters):
    """One PDF per chapter in PDF_DIR, remade only when out of date."""
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    # drop PDFs of chapters since renamed or removed
    wanted = {f"{name}.pdf" for _, name in chapters}
    for old in PDF_DIR.glob("*.pdf"):
        if old.name not in wanted:
            old.unlink()
    jobs = [(docx, PDF_DIR / f"{name}.pdf") for docx, name in chapters
            if not (PDF_DIR / f"{name}.pdf").exists()
            or (PDF_DIR / f"{name}.pdf").stat().st_mtime
            < docx.stat().st_mtime]
    if jobs:
        print(f"Making {len(jobs)} chapter PDF(s) ...")
        if PDF_MAKER != "word" or not word_to_pdf(jobs):
            # Word may have managed some before failing
            pandoc_to_pdf([(d, p) for d, p in jobs if not p.exists()
                           or p.stat().st_mtime < d.stat().st_mtime])
    return [PDF_DIR / f"{name}.pdf" for _, name in chapters]


def fresh_dir(d: Path):
    """An empty d: these folders hold only what this script puts there,
    so a stray or out-of-date file can't ride along into the submission."""
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)


def chapter_files(entries):
    """[(entry, docx, name)] for each toc.md entry whose .docx exists."""
    found = []
    for e in entries:
        docx = CHAP_DIR / f"{e['slug']}.docx"
        if not docx.exists():
            print(f"WARNING: {docx} not found", file=sys.stderr)
            continue
        found.append((e, docx, chapter_name(e)))
    return found


def main():
    site = load_site()
    entries = site.parse_toc()
    fresh_dir(WORD_OUT)
    fresh_dir(PDF_OUT)

    chapters = []
    for e, docx, name in chapter_files(entries):
        # drop copies left loose in PUB_DIR by older builds
        for old in (docx.name, f"{name}.docx", f"{name}.pdf"):
            (PUB_DIR / old).unlink(missing_ok=True)
        shutil.copy2(docx, WORD_OUT / f"{name}.docx")
        print(f"{docx} -> {WORD_OUT / (name + '.docx')}")
        chapters.append((docx, name))

    for pdf in make_pdfs(chapters):
        shutil.copy2(pdf, PDF_OUT / pdf.name)
    print(f"Copied {len(chapters)} chapter PDFs to {PDF_OUT}")
    # Palgrave wants individual chapter PDFs only: drop the combined
    # manuscript PDF that older builds made
    (PUB_DIR / f"{BOOK_NAME}-Manuscript.pdf").unlink(missing_ok=True)


def consent_forms():
    """Copy the consent forms into their own folder."""
    fresh_dir(CONSENT_DIR)
    for pdf in sorted(PERM_DIR.glob("*.pdf")):
        (PUB_DIR / pdf.name).unlink(missing_ok=True)   # older builds
        shutil.copy2(pdf, CONSENT_DIR / pdf.name)
    print(f"Copied consent forms to {CONSENT_DIR}")


def pandoc_json(args, text=None):
    """Run pandoc with JSON output and return the parsed document."""
    r = subprocess.run(["pandoc", *args, "-t", "json"], input=text,
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def plain(inlines) -> str:
    """The text of a list of pandoc JSON inlines, lower-cased letters and
    digits only, for comparing headings."""
    out = []
    def walk(x):
        if isinstance(x, dict):
            if x.get("t") == "Str":
                out.append(x["c"])
            else:
                walk(x.get("c"))
        elif isinstance(x, list):
            for y in x:
                walk(y)
    walk(inlines)
    return "".join(c for c in "".join(out).lower() if c.isalnum())


def fit_chapter(blocks, title_inlines):
    """Put a chapter's own headings under the book's chapter heading: drop
    any heading that just repeats the chapter title, and push the rest
    down a level, so none of them starts a new chapter."""
    title = plain(title_inlines)
    kept = []
    for b in blocks:
        if b.get("t") == "Header":
            level, attr, inl = b["c"]
            if plain(inl) == title:
                continue
            b = dict(b, c=[min(level + 1, 6), attr, inl])
        kept.append(b)
    return kept


def book_pdf():
    """The whole book as one PDF, made by pandoc: each chapter is read
    into pandoc's JSON form (so footnotes and images stay with their own
    chapter), given a chapter heading with its title and authors, and the
    lot is typeset in one xelatex run, with a table of contents."""
    site = load_site()
    found = chapter_files(site.parse_toc())
    media = Path(os.environ.get("TMP_DIR", "tmp")) / "book_media"
    shutil.rmtree(media, ignore_errors=True)
    book = None
    for e, docx, _ in found:
        who = " and ".join(n for n, _ in e["authors"])
        head = pandoc_json(["-f", "markdown"],
                           f"# {e['title']}\n\n*{who}*\n")
        chap = pandoc_json([str(docx), "--extract-media",
                            str((media / e["slug"]).resolve())])
        if book is None:
            book = dict(chap, meta={}, blocks=[])
        book["blocks"] += head["blocks"] + fit_chapter(
            chap["blocks"], head["blocks"][0]["c"][2])
        print(f"Added {docx}")
    # toc.md starts "# <title>", then "Edited by ..."
    top = [l.strip() for l in (TOP / "toc.md").read_text(
        encoding="utf-8").splitlines() if l.strip()]
    title, editors = top[0].lstrip("# "), top[1]
    subprocess.run(["pandoc", "-f", "json", "-o", str(BOOK_PDF),
                    "--pdf-engine=xelatex", "--toc", "--toc-depth=1",
                    "--top-level-division=chapter",
                    "-V", "documentclass=book", "-V", "classoption=oneside",
                    "-V", f"mainfont={PDF_FONT}",
                    "-M", f"title={title}", "-M", f"author={editors}"],
                   input=json.dumps(book), text=True, check=True)
    print(f"Made {BOOK_PDF} from {len(found)} chapters")


if __name__ == "__main__":
    if sys.argv[1:] == ["--consent"]:
        consent_forms()
    elif sys.argv[1:] == ["--book"]:
        book_pdf()
    else:
        main()
