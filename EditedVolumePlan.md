# Plan: move the shared book scripts into an `EditedVolume` repo

Status: **draft plan, not started.** Do this when a third edited volume
comes along (or sooner if the symlinks start to hurt).

## Why

Today the scripts live in JustifyingTheState and QuestioningTheState
reaches them through gitignored symlinks:

| QuestioningTheState | points to |
|---|---|
| `missing.py` | `../JustifyingTheState/missing.py` |
| `add_keyword_info.py` | `../JustifyingTheState/add_keyword_info.py` |
| `package_chaps.py` | `../JustifyingTheState/package_chaps.py` |
| `site.py` | `../JustifyingTheState/bin/site.py` |

Problems with this setup:

- **A fresh clone of QuestioningTheState doesn't build.** The links are
  gitignored, so they must be recreated by hand. Git worktrees don't get
  them either; we had to make absolute links in each worktree.
- **One book holds the code for every book.** A change made for one book
  ships to the others straight away, with no version to pin to or roll
  back to.
- **The makefiles have drifted apart.** QuestioningTheState's makefile
  has features JustifyingTheState's lacks: abstracts in chapter order,
  `exempt.txt`, and output folders made on demand.
- **There's no starting point for a new book.** A third volume would be
  set up by copying files from one of the others.

## Recommendation: an installable Python package

Make `EditedVolume` a small Python package on GitHub. Each book
installs it with

    pip install "git+https://github.com/gcallah/EditedVolume@v1.0"

and gets one command, `ev`, plus a shared makefile fragment.

Why a package rather than a git submodule:

- **Clones build without extra steps.** There are no symlinks, and no
  `git submodule update --init` to remember, so worktrees build too.
- **Each book can pin a version.** A finished book can stay on `v1.0`
  while a new one uses `v1.3`. That matters because these books then sit
  untouched for months.
- **One command works from any book's folder.** It's installed once and
  can replace the `./script.py` calls.

A submodule is the fallback: a `tools/` folder in each book that
points at a commit of EditedVolume. It's simpler, needs no install step
and pins just as well. But submodules are easy to get wrong: you have to
clone with `--recursive`, a submodule can be left on a detached HEAD, and
worktrees need extra steps. **Decision needed.**

## Proposed layout

    EditedVolume/
      pyproject.toml          # name "editedvolume"; needs Python >= 3.11
                              # (for tomllib); depends on pypdf
      README.md               # the book-folder conventions (below), commands
      src/editedvolume/
        cli.py                # `ev <command>`: dispatches to the modules below
        book.py               # shared: reads order.txt, authors.txt,
                              #   exempt.txt and toc.md (moved out of site.py)
        missing.py            # ev missing      (today: missing.py)
        keywords.py           # ev keywords     (today: add_keyword_info.py)
        package.py            # ev package / ev consent  (today: package_chaps.py)
        site.py               # ev site         (today: bin/site.py)
        edited_volume.mk      # the shared make rules (prod, parts, archive,
                              #   whats_missing, site, ...)
        templates/new_book/   # for `ev new`: makefile, order.txt, authors.txt,
                              #   exempt.txt, toc.md, site/site.toml, site/style.css
      tests/
        fixtures/tiny_book/   # a 3-chapter fake book
        test_*.py             # golden-output tests for each command

Each book's makefile then shrinks to just the book's own settings:

    ARCH_NAME = QuestioningTheState-Callahan-Komolafe
    GIT_ADD = docs
    include $(INI_HOME)/common.mk
    include $(shell ev mkpath)        # prints the path of edited_volume.mk

Things that stay in each book's own repo: the content (chapters,
abstracts, bios, addresses, keywords, permissions, images), `order.txt`,
`authors.txt`, `exempt.txt`, `toc.md`, `site/site.toml`,
`site/style.css`, `site/images/`, the built `docs/`, and `Proposal/`.

## Book-folder conventions to write down

The code already depends on these conventions, but nothing documents
them:

- **Folder and file names.** `chapters/<slug>.docx`, and
  `abstracts|bios|addresses|keywords/<slug>.md`,
  `permissions/<slug>.pdf` and `images/<slug>.jpg`. The slug is the
  author's surname in lower case.
- **`order.txt`.** One slug per line, in chapter order. `intro` is
  chapter 1.
- **`toc.md`.**
  - A `## Table of Contents` heading, followed by `1.` items.
  - Each item is a title, then a byline: either `[Name](bios/slug.md)`
    links or plain names.
  - The byline may give one shared affiliation or one per author.
- **`exempt.txt`.** Lines of the form `author part [part ...]`, for
  authors excused from a part of the package.
- **`keywords/<slug>.md`.** One comma-separated line, at most 6
  keywords, each starting with a capital letter.
- **Environment overrides.** `ORDER_FILE`, `CHAP_DIR`, `PUB_DIR`,
  `PDF_DIR`, `PDF_MAKER`, `PDF_FONT`, `BOOK_NAME`, `KWORD_OPTIONAL` and
  `SITE_OUT`.

## Prep that is cheap to do now (optional)

1. **Make the makefiles match.** Bring JustifyingTheState's makefile up
   to QuestioningTheState's: abstracts in chapter order, `exempt.txt`
   support and output folders made on demand. The two makefiles then
   differ only in their settings, which is exactly what
   `edited_volume.mk` will need.
2. **Separate the shared parsing from `site.py`.**
   - Move the `toc.md`, `order.txt` and `authors.txt` parsing into its
     own module.
   - `package_chaps.py` would then import that module directly. Today
     it loads `site.py` from a path next to itself, which breaks when
     the script is copied elsewhere.
3. **Rename the scripts to their future commands.** For example, keep a
   thin `missing.py` that calls the new code, so the makefiles keep
   working during the move.

## Migration steps (when we do it)

1. **Create the repo.** Make `gcallah/EditedVolume`, public like the
   books. Move the four scripts in with their git history, using
   `git filter-repo` on a copy of JustifyingTheState limited to those
   paths, or just a fresh commit if the history doesn't matter.
2. **Restructure the code.** Turn the scripts into the package layout
   above, keeping every command's behaviour the same.
3. **Add tests.**
   - Run each command on a tiny fixture book.
   - Build both real books with the old scripts and the new package,
     and diff the results. The `submission/` contents and `docs/` must
     come out the same, as we did when `site.py` became shared.
4. **Tag `v1.0`.**
5. **Switch JustifyingTheState over.**
   - `pip install` the package at `v1.0`.
   - Replace the `./script.py` calls in the makefile with `ev ...`, or
     with the include.
   - Delete the scripts from the repo.
   - Rebuild everything and diff the result.
6. **Switch QuestioningTheState over the same way.** Delete its
   symlinks and their `.gitignore` entries, and its worktree links.
7. **Add `ev new <Folder>`.** It creates a new book from the template,
   ready for the third volume.
8. **Update the agent notes.** That's `agents.md` and the memory notes
   that mention the symlinks.

## Open questions

- **Package or submodule?** I recommend the package.
- **Do we still need `InitFiles/common.mk`?** Its `%.md: %.docx` and
  `%.docx: %.md` rules cause the "Circular dependency" noise, and they
  are why `make -B` is unsafe here. `edited_volume.mk` could stop
  depending on it, or override just those two rules.
- **How should the site be themed?**
  - `site.toml` and `style.css` stay in each book.
  - Should the package ship a default `style.css`, so each book only
    overrides colours and fonts?
- **Which Python and where?** The scripts need Python 3.11 or later
  (we have 3.14). Install with `pipx` (a separate environment just for
  `ev`) or with plain `pip install --user`?
- **What about the non-Python tools?** `pandoc` and `xelatex`, plus
  Word if `PDF_MAKER=word`. Have `ev doctor` check for them, rather
  than failing halfway through a build?
