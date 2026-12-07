#!/usr/bin/env python3
"""
Build the GitHub Pages site for an edited book into docs/.

Shared by the book repos (JustifyingTheState, QuestioningTheState): run it
from the top of a book repo, e.g. via `make site`.  It works on the current
directory, never on the directory this script lives in.

Only the table of contents (toc.md), the abstracts (abstracts/*.md),
the bios (bios/*.md) and the author photos (images/<slug>.jpg, optional)
are published; nothing else in the repo is copied.
Chapter order comes from order.txt, which must match the entries in toc.md.

Everything particular to one book lives in that book's site/ directory:
    site/site.toml   title, editors, front-page copy, image credits, banners
    site/style.css   the book's theme
    site/images/     hero and banner art (banners in site/images/abstracts/)

toc.md entries may be plain text ("Title,\\nAuthor Name, Affiliation") or
use markdown links ("[Title](abstracts/x.md),\\n[Author](bios/slug.md), ...");
an author's slug comes from the bios/ link when there is one, otherwise from
the last word of their name.

Usage: site.py             (then commit docs/ and push)
Env:   SITE_OUT=dir        build somewhere other than ./docs (for testing)
Needs pandoc on the PATH and Python 3.11+.
"""

import html
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

TOP = Path.cwd()
OUT = Path(os.environ.get("SITE_OUT", TOP / "docs")).resolve()
ASSETS = TOP / "site"
PHOTOS = TOP / "images"         # author photos, named like the bios
CONFIG = ASSETS / "site.toml"

COMMONS = "https://commons.wikimedia.org/wiki/File:"
LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")


def check_top():
    """Refuse to run anywhere but the top of a book repo."""
    needed = [TOP / "toc.md", TOP / "order.txt", CONFIG, ASSETS / "style.css"]
    missing = [str(p.relative_to(TOP)) for p in needed if not p.exists()]
    if missing:
        sys.exit(f"site.py: run from the top of a book repo; {TOP} has no "
                 f"{', '.join(missing)}")


def load_config() -> dict:
    with CONFIG.open("rb") as f:
        cfg = tomllib.load(f)
    cfg.setdefault("intro_abstract", True)
    cfg.setdefault("banners", {})
    return cfg


C = {}          # the book's site.toml, loaded in main()


def md_to_html(text: str) -> str:
    return subprocess.run(["pandoc", "-f", "markdown", "-t", "html5",
                           "--wrap=none"],
                          input=text, capture_output=True, text=True,
                          check=True).stdout


def inline(text: str) -> str:
    """Escape a one-line string, keeping *emphasis*."""
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", html.escape(text.strip()))


def strip_rules(text: str) -> str:
    """Drop separator lines (==== or ****) the source files use."""
    return "\n".join(line for line in text.splitlines()
                     if not re.fullmatch(r"\s*[=*]{3,}\s*", line))


def paragraphs(text: str) -> list:
    return [p for p in re.split(r"\n\s*\n", strip_rules(text).strip()) if p.strip()]


def abstract_path(slug: str) -> Path:
    """abstracts/<slug>.md; the introduction's abstract may instead be
    intro.md at the top of the repo."""
    path = TOP / "abstracts" / f"{slug}.md"
    if slug == "intro" and not path.exists():
        return TOP / "intro.md"
    return path


def has_abstract(slug: str) -> bool:
    if slug == "intro" and not C["intro_abstract"]:
        return False
    return abstract_path(slug).exists()


def abstract_body(slug: str) -> str:
    """The abstract without its header: paragraph 1 is the title and
    paragraph 2 the author block (which may hold an email address).
    A top-level intro.md has a title but no author block."""
    path = abstract_path(slug)
    skip = 1 if path == TOP / "intro.md" else 2
    return "\n\n".join(paragraphs(path.read_text(encoding="utf-8"))[skip:])


def credit_html(c: dict) -> str:
    """A credit from site.toml: text plus either a Commons file name
    (public domain) or a ready-made link."""
    if "commons" in c:
        return (f'{c["credit"]} <a href="{COMMONS}{c["commons"]}">Public '
                f'domain, via Wikimedia Commons</a>.')
    return c["credit"]


def banner(slug: str) -> tuple:
    """The banner div for an abstract page and its footer credit."""
    b = C["banners"].get(slug)
    if b is None:
        return '<div class="banner"></div>', credit_html(C["abstract_banner"])
    div = (f'<div class="banner" style="background-image: url(\'../images/'
           f'abstracts/{slug}.jpg\'); background-position: center '
           f'{b["focus"]};"></div>')
    return div, credit_html(b)


def slug_for(name: str) -> str:
    return name.split()[-1].lower()


def split_affils(byline: str) -> tuple:
    """Split a byline with per-author affiliations, e.g.
    "[A](bios/a.md), Univ A, and [B](bios/b.md), Univ B", into the plain
    byline "[A](bios/a.md) and [B](bios/b.md)" and the list of affiliations.
    A byline with at most one affiliation, at the end, is shared by all the
    authors and gives ("whole byline", [])."""
    parts = re.split(r",?\s+and\s+(?=\[)", byline.strip())
    split = [p.partition(", ") for p in parts]
    if sum(1 for _, _, a in split if a) < 2:
        return byline, []
    return (" and ".join(n.rstrip(",") for n, _, _ in split),
            [a.rstrip(",").strip() for _, _, a in split])


def split_authors(byline: str) -> list:
    """[(name, slug)] from a byline, using bios/<slug>.md links if present."""
    authors = []
    for part in re.split(r"\s+and\s+", byline.strip()):
        m = LINK.fullmatch(part.strip())
        if m:
            name, target = m.groups()
            slug = Path(target).stem if "bios/" in target else slug_for(name)
        else:
            name, slug = part.strip(), slug_for(part)
        authors.append((name.strip(), slug))
    return authors


def parse_toc():
    """Return the list of entries in toc.md."""
    lines = (TOP / "toc.md").read_text(encoding="utf-8").splitlines()
    raw = []
    for line in lines[lines.index("## Table of Contents") + 1:]:
        if re.match(r"\d+\. ", line):
            raw.append([line.split(". ", 1)[1].strip()])
        elif line.strip() and raw:
            raw[-1].append(line.strip())
    order = [l.strip() for l in (TOP / "order.txt").read_text().splitlines()
             if l.strip()]
    if len(order) != len(raw):
        raise SystemExit(f"order.txt has {len(order)} names but toc.md has "
                         f"{len(raw)} entries")
    known = {l.strip() for l in (TOP / "authors.txt").read_text().splitlines()
             if l.strip()}
    entries = []
    for num, (slug, parts) in enumerate(zip(order, raw), start=1):
        affils = []
        if len(parts) == 1:          # "Introduction, Gene Callahan and ..."
            title, byline = parts[0].split(", ", 1)
            affil = ""
        else:
            title = parts[0].rstrip(",")
            # the byline may run over several lines ("[Name](...),\nAffil")
            byline, affils = split_affils(" ".join(parts[1:]))
            affil = ""
            if not affils:
                byline, _, affil = byline.partition(", ")
                byline = byline.rstrip(",")
        title = LINK.sub(r"\1", title)
        authors = split_authors(byline)
        for name, s in authors:
            if s not in known:
                raise SystemExit(f"toc.md author {name!r} ({s}) not in "
                                 f"authors.txt")
        if slug != "intro" and slug not in [s for _, s in authors]:
            raise SystemExit(f"order.txt {slug!r} doesn't match toc.md "
                             f"entry {num}: {byline}")
        entries.append(dict(num=num, slug=slug, title=title, authors=authors,
                            affil=affil.strip(), affils=affils,
                            abstract=has_abstract(slug)))
    return entries


def social_tags(title: str, path: str) -> str:
    """Open Graph and Twitter card tags, if site.toml gives the site's `url`
    and an [og] image (in site/images/, ideally 1200x630)."""
    if "url" not in C or "og" not in C:
        return ""
    base = C["url"].rstrip("/") + "/"
    og = C["og"]
    desc = html.escape(f'{C["title"]}: {C["description"]}')
    url = base + ("" if path == "index.html" else path)
    return f"""
<meta property="og:type" content="{"website" if path == "index.html" else "article"}">
<meta property="og:site_name" content="{html.escape(C["title"])}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{base}images/{og["image"]}">
<meta property="og:image:width" content="{og.get("width", 1200)}">
<meta property="og:image:height" content="{og.get("height", 630)}">
<meta property="og:image:alt" content="{html.escape(og["alt"].strip())}">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="{url}">"""


def page(title: str, body: str, root: str, kind: str, credit: str,
         path: str = "index.html") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{C["title"]}: {C["description"]}">{social_tags(title, path)}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{C["fonts"]}">
<link rel="stylesheet" href="{root}style.css">
</head>
<body class="{kind}">
<header class="masthead">
<a class="book" href="{root}index.html">{C["title"]}</a>
<span class="sub">{C["edited_by"]}</span>
</header>
{body}
<footer>
<p><a href="{root}index.html">Contents</a>
<a href="https://gcallah.github.io/">Gene Callahan</a></p>
<p class="credit">{credit}</p>
</footer>
</body>
</html>
"""


def author_links(authors, root: str, affils=()) -> str:
    """Linked author names, each followed by its own affiliation if any."""
    affils = list(affils) or [""] * len(authors)
    return " and ".join(
        f'<a href="{root}bios/{s}.html">{html.escape(n)}</a>'
        + (f'<span class="affil">{html.escape(a)}</span>' if a else "")
        for (n, s), a in zip(authors, affils))


def related_html() -> str:
    """The front page's optional 'related' line (site.toml `related`, HTML)."""
    rel = C.get("related", "").strip()
    return f'<p class="related">{rel}</p>\n' if rel else ""


def build_index(entries) -> str:
    items = []
    for e in entries:
        title = inline(e["title"])
        if e["abstract"]:
            title = f'<a href="abstracts/{e["slug"]}.html">{title}</a>'
        affil = f'<span class="affil">{html.escape(e["affil"])}</span>' \
            if e["affil"] else ""
        items.append(f"""<li>
<span class="num">{e["num"]}</span>
<div><span class="title">{title}</span>
<span class="byline">{author_links(e["authors"], "", e["affils"])}{affil}</span></div>
</li>""")
    editors = "\n".join(f"""<a class="editor" href="bios/{ed["slug"]}.html">
<img src="images/{ed["slug"]}.jpg" alt="{ed["name"]}">
<span class="name">{ed["name"]}</span>
<span class="role">{ed["affil"]}</span>
</a>""" for ed in C["editors"])
    hero = C["hero"]
    body = f"""<section class="hero">
<div class="hero-text">
<p class="kicker">{C["kicker"]}</p>
<h1>{C["title"]}</h1>
<p class="lede">{C["lede"].strip()}</p>
{related_html()}<p class="cta"><a href="#contents">Table of contents &darr;</a></p>
</div>
<figure class="hero-art"><img src="images/{hero["image"]}"
alt="{hero["alt"].strip()}"></figure>
</section>
<section class="editors">
<h2>The Editors</h2>
<div class="editor-row">
{editors}
</div>
</section>
<main id="contents">
<h2>Contents</h2>
<ol class="toc">
{chr(10).join(items)}
</ol>
<p class="hint">Click on a chapter title to read its abstract, or a contributor's
name to read their biography.</p>
</main>"""
    return page(C["title"], body, "", "home", credit_html(hero))


def build_abstract(e, prev, nxt) -> str:
    nav = ['<nav class="chapnav">']
    nav.append(f'<a class="prev" href="{prev["slug"]}.html">&larr; '
               f'{inline(prev["title"])}</a>' if prev else "<span></span>")
    nav.append('<a class="contents" href="../index.html#contents">Contents</a>')
    nav.append(f'<a class="next" href="{nxt["slug"]}.html">'
               f'{inline(nxt["title"])} &rarr;</a>' if nxt else "<span></span>")
    nav.append("</nav>")
    affil = f'<span class="affil">{html.escape(e["affil"])}</span>' \
        if e["affil"] else ""
    art, credit = banner(e["slug"])
    body = f"""{art}
<main class="paper">
<p class="kicker">Chapter {e["num"]} &middot; Abstract</p>
<h1>{inline(e["title"])}</h1>
<p class="byline">{author_links(e["authors"], "../", e["affils"])}{affil}</p>
<div class="text">
{md_to_html(abstract_body(e["slug"]))}
</div>
{chr(10).join(nav)}
</main>"""
    plain = re.sub(r"\*", "", e["title"])
    return page(f"{html.escape(plain)} · {C['title']}", body, "../",
                "abstract", credit, f"abstracts/{e['slug']}.html")


def build_bio(slug, name, affil, chapters) -> str:
    photo = f'<img class="portrait" src="../images/{slug}.jpg" ' \
        f'alt="{name}">' if (PHOTOS / f"{slug}.jpg").exists() else ""
    editors = [ed["slug"] for ed in C["editors"]]
    role = '<p class="kicker">Co-editor</p>' if slug in editors \
        else '<p class="kicker">Contributor</p>'
    text = md_to_html(strip_rules((TOP / "bios" / f"{slug}.md")
                                  .read_text(encoding="utf-8")))
    links = []
    for e in chapters:
        t = inline(e["title"])
        if e["abstract"]:
            t = f'<a href="../abstracts/{e["slug"]}.html">{t}</a>'
        links.append(f'<li><span class="num">Chapter {e["num"]}</span> {t}</li>')
    body = f"""<div class="banner"></div>
<main class="paper">
{role}
<div class="bio-head">{photo}
<div><h1>{html.escape(name)}</h1>
{f'<p class="byline"><span class="affil">{html.escape(affil)}</span></p>' if affil else ""}
</div></div>
<div class="text">
{text}
</div>
<h2>In this volume</h2>
<ul class="chapters">
{chr(10).join(links)}
</ul>
</main>"""
    return page(f"{html.escape(name)} · {C['title']}", body, "../", "bio",
                credit_html(C["bio_banner"]), f"bios/{slug}.html")


def main():
    check_top()
    C.update(load_config())
    entries = parse_toc()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "abstracts").mkdir(parents=True)
    (OUT / "bios").mkdir()
    shutil.copytree(ASSETS / "images", OUT / "images")
    for photo in PHOTOS.glob("*.jpg"):
        shutil.copy(photo, OUT / "images")
    shutil.copy(ASSETS / "style.css", OUT / "style.css")
    (OUT / ".nojekyll").touch()

    (OUT / "index.html").write_text(build_index(entries))

    chaps = [e for e in entries if e["abstract"]]
    for i, e in enumerate(chaps):
        prev = chaps[i - 1] if i > 0 else None
        nxt = chaps[i + 1] if i + 1 < len(chaps) else None
        (OUT / "abstracts" / f"{e['slug']}.html").write_text(
            build_abstract(e, prev, nxt))

    people = {}         # slug -> (name, affiliation, [entries])
    for e in entries:
        own = e["affils"] or [e["affil"]] * len(e["authors"])
        for (name, slug), aff in zip(e["authors"], own):
            n, a, chs = people.get(slug, (name, "", []))
            people[slug] = (n, a or aff, chs + [e])
    for slug, (name, affil, chs) in people.items():
        (OUT / "bios" / f"{slug}.html").write_text(
            build_bio(slug, name, affil, chs))
    print(f"site: built {OUT} ({len(chaps)} abstracts, {len(people)} bios)")


if __name__ == "__main__":
    main()
