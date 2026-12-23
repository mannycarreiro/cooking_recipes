"""Zensical macros module: render the homepage's category chips and recipe
cards from the recipe files, so there is no hand-maintained list.

Each recipe is a markdown file under ``docs/Receitas/`` with front matter
``tags``. A recipe is listed under every category it is tagged with. The
categories (order, labels, icons) live in mkdocs.yml under extra.categories,
which the recipe-page template (overrides/main.html) also reads.

docs/index.md calls ``{{ recipe_home() }}``; only pages with
``render_macros: true`` are rendered (mkdocs.yml sets render_by_default off).
"""
from __future__ import annotations

import posixpath
import re
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

import yaml
from zensical_ui import get_theme_dir

RECIPE_DIR = "Receitas"
FALLBACK = "outras"

_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.S)
_H1 = re.compile(r"^#\s+(.+?)\s*$", re.M)
_QUOTE = re.compile(r"^>\s*(.+?)\s*$", re.M)
_MD_IMG = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")
_HTML_IMG = re.compile(r"<img[^>]*\bsrc=[\"']([^\"']+)")
_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def _sort_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def _plain(text: str) -> str:
    """Strip markdown links/emphasis and emoji-ish symbols from a one-liner."""
    text = _MD_LINK.sub(r"\1", text).replace("**", "").replace("*", "")
    text = "".join(c for c in text if unicodedata.category(c) != "So")
    return re.sub(r"\s+", " ", text).strip()


def _icon(name: str) -> str:
    path = Path(get_theme_dir()) / ".icons" / f"{name}.svg"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _parse(path: Path, docs_dir: Path, categories: dict) -> dict | None:
    match = _FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        return None
    meta = yaml.safe_load(match.group(1)) or {}
    body = match.group(2)
    tags = [str(t).strip().lower() for t in meta.get("tags") or []]
    slugs = [t if t in categories else FALLBACK for t in tags] or [FALLBACK]
    h1 = _H1.search(body)
    quote_line = _QUOTE.search(body)
    img = _MD_IMG.search(body) or _HTML_IMG.search(body)
    src_uri = path.relative_to(docs_dir).as_posix()

    image = None
    if img:
        src = img.group(1)
        if re.match(r"^https?://", src):
            image = src
        else:  # relative to the site root, where the homepage lives
            image = quote(posixpath.normpath(posixpath.join(posixpath.dirname(src_uri), src)))

    title = h1.group(1) if h1 else path.stem
    return {
        "title": title,
        "subtitle": _plain(quote_line.group(1)) if quote_line else "",
        "url": quote(f"{src_uri[:-3]}/"),  # directory URLs: Receitas/Name/
        "image": image,
        "slugs": list(dict.fromkeys(slugs)),
        "sort": _sort_key(title),
    }


def _t(pt: str, en: str) -> str:
    """Bilingual label, same markup as overrides/partials/i18n.html."""
    return (f'<span class="l-pt" lang="pt">{escape(pt)}</span>'
            f'<span class="l-en" lang="en">{escape(en)}</span>')


def _render(recipes: list[dict], categories: dict, titles: dict) -> str:
    groups = {slug: [] for slug in categories}
    for recipe in sorted(recipes, key=lambda r: r["sort"]):
        for slug in recipe["slugs"]:
            groups[slug].append(recipe)
    groups = {slug: items for slug, items in groups.items() if items}
    count = len(recipes)

    out = ['<div class="home">', '<header class="home__hero">',
           f'<h1 class="home__title">{_t(titles.get("pt", ""), titles.get("en", ""))}</h1>',
           f'<p class="home__lede">{_t(f"{count} receitas de culinária e pastelaria", f"{count} cooking & baking recipes")}</p>',
           f'<label class="home__search" for="__search">{_icon("material/magnify")}'
           f'<span>{_t("Procurar receitas", "Search recipes")}</span></label>',
           '</header>',
           '<nav class="chips" aria-label="Categorias / Categories">',
           '<span class="chips__indicator" aria-hidden="true"></span>',
           '<button class="chip" type="button" data-filter="all" aria-pressed="true">'
           f'<span class="chip__label">{_t("Todas", "All")} <span class="chip__count">{count}</span></span></button>']
    for slug, items in groups.items():
        cat = categories[slug]
        out.append(f'<button class="chip" type="button" data-filter="{slug}" aria-pressed="false">'
                   f'<span class="chip__label">{_t(cat["label"], cat["label_en"])} '
                   f'<span class="chip__count">{len(items)}</span></span></button>')
    out.append('</nav>')

    i = 0
    for slug, items in groups.items():
        cat = categories[slug]
        out.append(f'<section class="shelf" data-category="{slug}" aria-labelledby="cat-{slug}">'
                   f'<h2 class="shelf__title" id="cat-{slug}">{_t(cat["label"], cat["label_en"])}</h2>'
                   '<ul class="cards" role="list">')
        for recipe in items:
            if recipe["image"]:
                media = (f'<img src="{escape(recipe["image"])}" alt="" loading="lazy" decoding="async">')
            else:
                media = f'<span class="card__icon" aria-hidden="true">{_icon(cat["icon"])}</span>'
            subtitle = (f'<span class="card__subtitle">{escape(recipe["subtitle"])}</span>'
                        if recipe["subtitle"] else "")
            out.append(f'<li style="--i: {i}"><a class="card cat--{slug}" href="{recipe["url"]}">'
                       f'<div class="card__media">{media}</div>'
                       f'<div class="card__body"><span class="card__title">{escape(recipe["title"])}</span>'
                       f'{subtitle}</div></a></li>')
            i += 1
        out.append('</ul></section>')
    out.append('<span id="vt-ready" hidden></span></div>')
    # One line per element and no blank lines: Markdown passes it through as raw HTML.
    return "\n".join(out)


def define_env(env):
    @env.macro
    def recipe_home() -> str:
        docs_dir = Path(env.project_dir) / env.conf.get("docs_dir", "docs")
        categories = env.conf.get("extra", {}).get("categories", {})
        recipes = [r for p in sorted((docs_dir / RECIPE_DIR).glob("*.md"))
                   if (r := _parse(p, docs_dir, categories))]
        titles = (env.page.meta.get("titles") if env.page else None) or {}
        return _render(recipes, categories, titles)
