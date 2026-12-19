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

# Display order, label and Material icon per category tag.
CATEGORIES = {
    "bolos": ("Bolos", "material/cake-variant"),
    "tartes": ("Tartes", "material/chart-pie"),
    "pudins": ("Pudins e outros", "material/cupcake"),
    "doces": ("Doces", "material/candy"),
    "aperitivos": ("Aperitivos", "material/cheese"),
    "sopa": ("Sopas", "material/bowl-mix"),
    "carne": ("Carne", "material/food-steak"),
    "galinha": ("Galinha", "material/food-drumstick"),
    "peixe": ("Peixe", "material/fish"),
    "molhos": ("Molhos", "material/bottle-tonic"),
    "acompanhamentos": ("Acompanhamentos", "material/rice"),
}
FALLBACK = ("Outras", "material/silverware-fork-knife")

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
    label, icon = CATEGORIES.get(slug, FALLBACK)
    return {"slug": slug if slug in CATEGORIES else "outras", "label": label, "icon": icon}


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


def on_page_context(context, page, config, nav):
    if page.file.src_uri == "index.md":
        context["recipe_groups"] = _grouped()
        context["recipe_count"] = len(_recipes)
    elif page.file.src_uri.startswith(RECIPE_DIR):
        tags = [str(t).strip().lower() for t in (page.meta.get("tags") or [])]
        context["recipe_category"] = _category(tags[0] if tags else "")
    return context
