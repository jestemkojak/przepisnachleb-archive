"""Load committed recipe markdown into Recipe records."""
import re
from dataclasses import dataclass
from pathlib import Path

_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_CATEGORY_RE = re.compile(r"^\*([^*\n]+)\*\s*$", re.MULTILINE)


@dataclass
class Recipe:
    slug: str
    title: str
    date: str | None
    categories: list[str]
    source: str
    summary: str


def _frontmatter(text):
    """Return (metadata dict, body) splitting a leading --- ... --- block."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    block = text[3:end].strip("\n")
    body = text[end + 4:]
    meta = {}
    for line in block.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    return meta, body


def _first_paragraph(body, start):
    for line in body[start:].splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith(("#", "*", "![", "<")):
            return stripped
    return ""


def parse_recipe(text, slug):
    meta, body = _frontmatter(text)
    title_m = _TITLE_RE.search(body)
    title = title_m.group(1).strip() if title_m else slug
    cat_m = _CATEGORY_RE.search(body)
    categories = []
    if cat_m:
        categories = [c.strip() for c in cat_m.group(1).split(",") if c.strip()]
    summary_start = cat_m.end() if cat_m else (title_m.end() if title_m else 0)
    return Recipe(
        slug=slug,
        title=title,
        date=meta.get("date") or None,
        categories=categories,
        source=meta.get("source", ""),
        summary=_first_paragraph(body, summary_start),
    )


def load_catalog(recipes_root):
    recipes = []
    for path in sorted(Path(recipes_root).glob("*/index.md")):
        text = path.read_text(encoding="utf-8")
        recipes.append(parse_recipe(text, path.parent.name))
    return recipes
