"""MkDocs hook: collect recipe metadata so the homepage and recipe pages can
render cards, category chips and back links without hand-maintained lists.

Each recipe is a markdown file under ``Receitas/`` with front matter ``tags``.
A recipe is listed under every category it is tagged with; the first tag is
its main category (shown on the recipe page).
"""
from __future__ import annotations

import posixpath
import re
import unicodedata

import yaml

RECIPE_DIR = "Receitas/"

# Display order, Portuguese label, English label and Material icon per tag.
CATEGORIES = {
    "bolos": ("Bolos", "Cakes", "material/cake-variant"),
    "tartes": ("Tartes", "Tarts", "material/chart-pie"),
    "pudins": ("Pudins e outros", "Puddings & more", "material/cupcake"),
    "doces": ("Doces", "Sweets", "material/candy"),
    "aperitivos": ("Aperitivos", "Appetizers", "material/cheese"),
    "sopa": ("Sopas", "Soups", "material/bowl-mix"),
    "carne": ("Carne", "Meat", "material/food-steak"),
    "galinha": ("Galinha", "Chicken", "material/food-drumstick"),
    "peixe": ("Peixe", "Fish", "material/fish"),
    "molhos": ("Molhos", "Sauces", "material/bottle-tonic"),
    "acompanhamentos": ("Acompanhamentos", "Sides", "material/rice"),
}
FALLBACK = ("Outras", "Other", "material/silverware-fork-knife")

# Main recipe section headings, shown in the active language.
SECTIONS = {
    "ingredients": ("Ingredientes", "Ingredients"),
    "steps": ("Preparação", "Preparation"),
}
_SECTION_H2 = re.compile(
    r"<h2\b([^>]*)>\s*(Ingredientes|Ingredients|Preparação|Preparation)(?![\w])",
    re.I,
)

_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.S)
_H1 = re.compile(r"^#\s+(.+?)\s*$", re.M)
_QUOTE = re.compile(r"^>\s*(.+?)\s*$", re.M)
_MD_IMG = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")
_HTML_IMG = re.compile(r"<img[^>]*\bsrc=[\"']([^\"']+)")
_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")

_recipes: list[dict] = []


def _sort_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def _category(slug: str) -> dict:
    label, label_en, icon = CATEGORIES.get(slug, FALLBACK)
    slug = slug if slug in CATEGORIES else "outras"
    return {"slug": slug, "label": label, "label_en": label_en, "icon": icon}


def _plain(text: str) -> str:
    """Strip markdown links/emphasis and emoji-ish symbols from a one-liner."""
    text = _MD_LINK.sub(r"\1", text).replace("**", "").replace("*", "")
    text = "".join(c for c in text if unicodedata.category(c) != "So")
    return re.sub(r"\s+", " ", text).strip()


def _parse(file) -> dict | None:
    match = _FRONT_MATTER.match(file.content_string)
    if not match:
        return None
    meta = yaml.safe_load(match.group(1)) or {}
    body = match.group(2)
    tags = [str(t).strip().lower() for t in meta.get("tags") or []]
    h1 = _H1.search(body)
    quote = _QUOTE.search(body)
    img = _MD_IMG.search(body) or _HTML_IMG.search(body)

    image = None
    if img:
        src = img.group(1)
        if re.match(r"^https?://", src):
            image = src
        else:  # make relative to the site root (homepage lives there)
            image = posixpath.normpath(posixpath.join(posixpath.dirname(file.src_uri), src))

    title = h1.group(1) if h1 else file.name
    return {
        "title": title,
        "subtitle": _plain(quote.group(1)) if quote else "",
        "url": file.url,
        "image": image,
        "categories": [_category(t) for t in tags] or [_category("")],
        "sort": _sort_key(title),
    }


def on_files(files, config):
    _recipes.clear()
    for file in files.documentation_pages():
        if file.src_uri.startswith(RECIPE_DIR):
            recipe = _parse(file)
            if recipe:
                _recipes.append(recipe)
    return files


def _grouped() -> list[dict]:
    order = list(CATEGORIES) + ["outras"]
    groups: dict[str, dict] = {}
    for recipe in sorted(_recipes, key=lambda r: r["sort"]):
        for cat in recipe["categories"]:
            group = groups.setdefault(cat["slug"], {**cat, "recipes": []})
            if recipe not in group["recipes"]:
                group["recipes"].append(recipe)
    return [groups[s] for s in order if s in groups]


def _bilingual_heading(match: re.Match) -> str:
    word = match.group(2).lower()
    key = "ingredients" if word.startswith("ingredient") else "steps"
    pt, en = SECTIONS[key]
    return (
        f'<h2{match.group(1)} data-section="{key}">'
        f'<span class="l-pt" lang="pt">{pt}</span> <span class="l-en" lang="en">{en}</span>'
    )


def on_page_content(html, page, config, files):
    if page.file.src_uri.startswith(RECIPE_DIR):
        html = _SECTION_H2.sub(_bilingual_heading, html)
    return html


def on_page_context(context, page, config, nav):
    if page.file.src_uri == "index.md":
        context["recipe_groups"] = _grouped()
        context["recipe_count"] = len(_recipes)
    elif page.file.src_uri.startswith(RECIPE_DIR):
        tags = [str(t).strip().lower() for t in (page.meta.get("tags") or [])]
        context["recipe_category"] = _category(tags[0] if tags else "")
    return context
