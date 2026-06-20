# MkDocs GitHub Pages Site — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish the 219 restored recipes as a static MkDocs Material site on GitHub Pages, built from the committed markdown in `recipes/`.

**Architecture:** A new Python package `site_build` reads `recipes/<slug>/index.md`, copies each recipe (with its `images/`) into a generated `site_src/` tree, appends a Web Archive source footer, and emits a home page, one index page per category, and a `SUMMARY.md` nav. MkDocs Material builds `site_src/` into `site/`; GitHub Actions deploys it on push to `master`.

**Tech Stack:** Python 3.11+ (stdlib only for `site_build`), pytest, MkDocs Material, `mkdocs-literate-nav`.

## Global Constraints

- **Site language is Polish; all code, identifiers, comments, and git commits are English.** Only user-visible strings (page copy, category names, footer) are Polish.
- `site_build` uses the **Python standard library only** (no new runtime deps in the package itself). New project deps are limited to `mkdocs-material` and `mkdocs-literate-nav`.
- Follow existing code style: plain module functions + small `@dataclass` records, no classes-with-methods, no framework. Mirror the `recipe_md` package.
- Tests use pytest with `tmp_path`; no fixtures/conftest. Test files live in `tests/test_site_build_*.py`.
- MkDocs input dir is `site_src/` (NOT `docs/`, which holds specs). MkDocs output dir is the default `site/`.
- Recipe markdown in `recipes/` is the single source of truth; `site_src/`, `site/`, and `wayback_site/` are all generated/gitignored.

## File Structure

| File | Responsibility |
|------|----------------|
| `site_build/__init__.py` | Package docstring. |
| `site_build/catalog.py` | `Recipe` dataclass; parse one md file; load `recipes/`. |
| `site_build/categories.py` | Category taxonomy: order, umbrella rule, slugify, grouping, sort key. |
| `site_build/pages.py` | Render home page, category index pages, source footer. |
| `site_build/nav.py` | Render `SUMMARY.md` for `mkdocs-literate-nav`. |
| `site_build/build.py` | `Config` + `build()` orchestration. |
| `site_build/__main__.py` | CLI entry point `python -m site_build`. |
| `mkdocs.yml` | MkDocs Material config (Polish). |
| `.github/workflows/deploy.yml` | Build + deploy to GitHub Pages. |
| `requirements.txt` | Add MkDocs deps (modify). |
| `.gitignore` | Un-ignore `recipes/`; ignore `wayback_site/`, `site_src/` (modify). |
| `wayback_restore/__main__.py` | Change `--out` default to `wayback_site` (modify). |
| `recipe_md/__main__.py` | Change `--site` default to `wayback_site` (modify). |
| `tests/test_cli.py` | Update wayback default-out assertion (modify). |
| `tests/test_recipe_cli.py` | Update recipe_md default-site assertion (modify). |
| `tests/test_site_build_catalog.py` | Tests for `catalog.py`. |
| `tests/test_site_build_categories.py` | Tests for `categories.py`. |
| `tests/test_site_build_pages.py` | Tests for `pages.py`. |
| `tests/test_site_build_nav.py` | Tests for `nav.py`. |
| `tests/test_site_build_build.py` | Smoke test for `build()`. |
| `README.md` | Add Website section; fix `--out` default (modify). |

---

### Task 1: Repo prep — free `site/`, update tool defaults, add deps

Frees the `site/` directory for MkDocs output by renaming the Wayback dump, points both existing tools at the new location, un-ignores `recipes/`, and installs the MkDocs dependencies. Deliverable: existing test suite green with the new defaults, and `mkdocs` importable.

**Files:**
- Rename: `site/` → `wayback_site/` (on disk; both are gitignored)
- Modify: `wayback_restore/__main__.py:20`
- Modify: `recipe_md/__main__.py` (the `--site` default line)
- Modify: `tests/test_cli.py:17`
- Modify: `tests/test_recipe_cli.py:10`
- Modify: `.gitignore`
- Modify: `requirements.txt`

- [ ] **Step 1: Rename the Wayback dump directory**

```bash
mv site wayback_site
ls -d wayback_site
```
Expected: `wayback_site` listed. (If `site/` does not exist, skip — nothing to free.)

- [ ] **Step 2: Update the failing CLI default tests first**

In `tests/test_cli.py`, change line 17 from:
```python
    assert cfg.out == Path("site")
```
to:
```python
    assert cfg.out == Path("wayback_site")
```

In `tests/test_recipe_cli.py`, change line 10 from:
```python
    assert cfg.site == Path("site")
```
to:
```python
    assert cfg.site == Path("wayback_site")
```

- [ ] **Step 3: Run the two tests to verify they now fail**

Run: `.venv/bin/python -m pytest tests/test_cli.py::test_build_config_defaults tests/test_recipe_cli.py::test_build_config_defaults -v`
Expected: FAIL — both assert the old `site` default still produced by the code.

- [ ] **Step 4: Update the tool defaults to match**

In `wayback_restore/__main__.py`, change the `--out` default (line 20):
```python
    parser.add_argument("--out", type=Path, default=Path("wayback_site"))
```

In `recipe_md/__main__.py`, change the `--site` default line:
```python
    parser.add_argument("--site", type=Path, default=Path("wayback_site"))
```

- [ ] **Step 5: Run the full suite to verify green**

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (all tests, including the two updated defaults).

- [ ] **Step 6: Un-ignore recipes and ignore generated dirs**

In `.gitignore`, remove the `recipes/` line. Then ensure these lines are present (add the two that are missing):
```
site/
wayback_site/
site_src/
```
(`site/` is already present and now refers to the MkDocs output — keep it.)

- [ ] **Step 7: Add MkDocs dependencies**

Append to `requirements.txt`:
```
mkdocs-material
mkdocs-literate-nav
```

- [ ] **Step 8: Install dependencies**

Run: `.venv/bin/pip install -r requirements.txt`
Then verify: `.venv/bin/python -c "import mkdocs, material, mkdocs_literate_nav; print('ok')"`
Expected: `ok`

- [ ] **Step 9: Commit**

```bash
git add wayback_restore/__main__.py recipe_md/__main__.py tests/test_cli.py tests/test_recipe_cli.py .gitignore requirements.txt
git commit -m "chore: free site/ dir for mkdocs output and add mkdocs deps"
```

---

### Task 2: `catalog.py` — parse and load recipe markdown

Parses a committed recipe `index.md` into a `Recipe` record and loads the whole `recipes/` tree.

**Files:**
- Create: `site_build/__init__.py`
- Create: `site_build/catalog.py`
- Test: `tests/test_site_build_catalog.py`

**Interfaces:**
- Produces:
  - `Recipe(slug: str, title: str, date: str | None, categories: list[str], source: str, summary: str)` — dataclass.
  - `parse_recipe(text: str, slug: str) -> Recipe`
  - `load_catalog(recipes_root) -> list[Recipe]` (sorted by slug)

- [ ] **Step 1: Write the failing test**

Create `tests/test_site_build_catalog.py`:
```python
from site_build.catalog import Recipe, parse_recipe, load_catalog

MD = """---
source: http://przepisnachleb.pl:80/bajgle/
date: 2013-04-04
---

# Bajgle

*Inne wypieki*

Bułki w innym wydaniu – gotowane, a później pieczone.

## Składniki
"""


def test_parse_recipe_reads_frontmatter_title_category_summary():
    r = parse_recipe(MD, "bajgle")
    assert r.slug == "bajgle"
    assert r.title == "Bajgle"
    assert r.date == "2013-04-04"
    assert r.source == "http://przepisnachleb.pl:80/bajgle/"
    assert r.categories == ["Inne wypieki"]
    assert r.summary == "Bułki w innym wydaniu – gotowane, a później pieczone."


def test_parse_recipe_splits_multiple_categories():
    md = MD.replace("*Inne wypieki*", "*Chleb, Chleb na zakwasie*")
    r = parse_recipe(md, "x")
    assert r.categories == ["Chleb", "Chleb na zakwasie"]


def test_parse_recipe_missing_date_is_none():
    md = MD.replace("date: 2013-04-04\n", "")
    r = parse_recipe(md, "x")
    assert r.date is None


def test_load_catalog_reads_tree_sorted(tmp_path):
    for slug in ("zur", "bajgle"):
        d = tmp_path / slug
        d.mkdir()
        (d / "index.md").write_text(MD, encoding="utf-8")
    recipes = load_catalog(tmp_path)
    assert [r.slug for r in recipes] == ["bajgle", "zur"]
    assert all(isinstance(r, Recipe) for r in recipes)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_site_build_catalog.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'site_build'`

- [ ] **Step 3: Write the package init and implementation**

Create `site_build/__init__.py`:
```python
"""Generate the MkDocs input tree from the committed recipe markdown."""
```

Create `site_build/catalog.py`:
```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_site_build_catalog.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add site_build/__init__.py site_build/catalog.py tests/test_site_build_catalog.py
git commit -m "feat: add site_build catalog parsing of recipe markdown"
```

---

### Task 3: `categories.py` — taxonomy, slugs, grouping, ordering

Defines the category order, the "Chleb" umbrella rule, the Polish-aware slugify, and groups recipes into ordered category sections.

**Files:**
- Create: `site_build/categories.py`
- Test: `tests/test_site_build_categories.py`

**Interfaces:**
- Consumes: `Recipe` (Task 2) — uses `.categories` and `.title`.
- Produces:
  - `slugify(text: str) -> str`
  - `category_filename(category: str) -> str` (e.g. `"chleb-na-zakwasie.md"`)
  - `normalize_categories(categories: list[str]) -> list[str]`
  - `recipe_sort_key(recipe: Recipe) -> str`
  - `group_by_category(recipes: list[Recipe]) -> dict[str, list[Recipe]]`
  - `ordered_categories(groups: dict) -> list[str]`
  - Module constants `CATEGORY_ORDER: list[str]`, `UMBRELLA = "Chleb"`

- [ ] **Step 1: Write the failing test**

Create `tests/test_site_build_categories.py`:
```python
from site_build.catalog import Recipe
from site_build.categories import (
    slugify, category_filename, normalize_categories,
    group_by_category, ordered_categories,
)


def _r(slug, title, categories):
    return Recipe(slug=slug, title=title, date=None,
                  categories=categories, source="", summary="")


def test_slugify_handles_polish_diacritics():
    assert slugify("Chleb na drożdżach") == "chleb-na-drozdzach"
    assert slugify("Inne wypieki") == "inne-wypieki"
    assert category_filename("Chleb na zakwasie") == "chleb-na-zakwasie.md"


def test_normalize_drops_umbrella_only_when_specific_present():
    assert normalize_categories(["Chleb", "Chleb na zakwasie"]) == ["Chleb na zakwasie"]
    assert normalize_categories(["Chleb"]) == ["Chleb"]
    assert normalize_categories(["Dodatki"]) == ["Dodatki"]


def test_group_by_category_puts_multicategory_recipe_in_each():
    recipes = [
        _r("a", "A", ["Chleb", "Chleb na zakwasie"]),
        _r("b", "B", ["Inne wypieki"]),
    ]
    groups = group_by_category(recipes)
    assert [r.slug for r in groups["Chleb na zakwasie"]] == ["a"]
    assert [r.slug for r in groups["Inne wypieki"]] == ["b"]
    assert "Chleb" not in groups  # umbrella dropped because specific present


def test_ordered_categories_uses_known_order_then_extras():
    groups = {"Dodatki": [], "Chleb na zakwasie": [], "Zzz": []}
    assert ordered_categories(groups) == ["Chleb na zakwasie", "Dodatki", "Zzz"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_site_build_categories.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'site_build.categories'`

- [ ] **Step 3: Write the implementation**

Create `site_build/categories.py`:
```python
"""Recipe category taxonomy: order, umbrella rule, slugs, and grouping."""
from collections import defaultdict

CATEGORY_ORDER = [
    "Chleb na zakwasie",
    "Chleb na drożdżach",
    "Inne wypieki",
    "Dodatki",
]
UMBRELLA = "Chleb"

_PL_MAP = str.maketrans({
    "ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n",
    "ó": "o", "ś": "s", "ź": "z", "ż": "z",
})


def slugify(text):
    base = text.lower().translate(_PL_MAP)
    slug = "".join(ch if ch.isalnum() else "-" for ch in base)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def category_filename(category):
    return f"{slugify(category)}.md"


def normalize_categories(categories):
    cats = list(categories)
    if UMBRELLA in cats and len(cats) > 1:
        cats = [c for c in cats if c != UMBRELLA]
    return cats


def recipe_sort_key(recipe):
    return slugify(recipe.title)


def group_by_category(recipes):
    groups = defaultdict(list)
    for recipe in recipes:
        for category in normalize_categories(recipe.categories):
            groups[category].append(recipe)
    return dict(groups)


def ordered_categories(groups):
    known = [c for c in CATEGORY_ORDER if c in groups]
    extra = sorted((c for c in groups if c not in CATEGORY_ORDER), key=slugify)
    return known + extra
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_site_build_categories.py -v`
Expected: PASS (4 tests)

- [ ] **Step 5: Commit**

```bash
git add site_build/categories.py tests/test_site_build_categories.py
git commit -m "feat: add site_build category taxonomy and grouping"
```

---

### Task 4: `pages.py` — home page, category pages, source footer

Renders the Polish home page, one index page per category, and the per-recipe Web Archive source footer.

**Files:**
- Create: `site_build/pages.py`
- Test: `tests/test_site_build_pages.py`

**Interfaces:**
- Consumes: `Recipe` (Task 2); `category_filename`, `ordered_categories`, `recipe_sort_key` (Task 3).
- Produces:
  - `wayback_url(recipe: Recipe) -> str`
  - `source_footer(recipe: Recipe) -> str`
  - `render_home(groups: dict) -> str`
  - `render_category_page(category: str, recipes: list[Recipe]) -> str`

- [ ] **Step 1: Write the failing test**

Create `tests/test_site_build_pages.py`:
```python
from site_build.catalog import Recipe
from site_build.pages import (
    wayback_url, source_footer, render_home, render_category_page,
)


def _r(slug, title, categories, date=None, source="http://x/p/"):
    return Recipe(slug=slug, title=title, date=date,
                  categories=categories, source=source, summary="")


def test_wayback_url_uses_timestamp_when_date_present():
    r = _r("p", "P", ["Dodatki"], date="2013-04-04", source="http://x/p/")
    assert wayback_url(r) == "https://web.archive.org/web/20130404/http://x/p/"


def test_wayback_url_falls_back_to_plain_source_without_date():
    r = _r("p", "P", ["Dodatki"], date=None, source="http://x/p/")
    assert wayback_url(r) == "http://x/p/"


def test_source_footer_is_polish_and_links_archive():
    r = _r("p", "P", ["Dodatki"], date="2013-04-04")
    footer = source_footer(r)
    assert footer.startswith("\n\n---\n\n")
    assert "Źródło:" in footer
    assert "web.archive.org/web/20130404/" in footer


def test_render_home_lists_categories_in_order_with_counts():
    groups = {
        "Dodatki": [_r("a", "A", ["Dodatki"])],
        "Chleb na zakwasie": [_r("b", "B", ["Chleb na zakwasie"])],
    }
    md = render_home(groups)
    assert md.startswith("# Przepis na chleb\n")
    # known order: zakwasie before Dodatki
    assert md.index("chleb-na-zakwasie.md") < md.index("dodatki.md")
    assert "(1)" in md


def test_render_category_page_sorts_and_links_recipes():
    recipes = [_r("zur", "Żur", ["Dodatki"]), _r("bajgle", "Bajgle", ["Dodatki"])]
    md = render_category_page("Dodatki", recipes)
    assert md.startswith("# Dodatki\n")
    # Bajgle (slug key "bajgle") sorts before Żur (slug key "zur")
    assert md.index("../recipes/bajgle/index.md") < md.index("../recipes/zur/index.md")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_site_build_pages.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'site_build.pages'`

- [ ] **Step 3: Write the implementation**

Create `site_build/pages.py`:
```python
"""Render the home page, category index pages, and recipe source footers."""
from .categories import category_filename, ordered_categories, recipe_sort_key

SITE_TITLE = "Przepis na chleb"
_INTRO = (
    "Archiwum przepisów na chleb i domowe wypieki z bloga "
    "przepisnachleb.pl, odtworzone z Web Archive."
)


def wayback_url(recipe):
    if recipe.date:
        timestamp = recipe.date.replace("-", "")
        return f"https://web.archive.org/web/{timestamp}/{recipe.source}"
    return recipe.source


def source_footer(recipe):
    return (
        "\n\n---\n\n"
        f"*Źródło: [oryginalny przepis (Web Archive)]({wayback_url(recipe)})*\n"
    )


def render_home(groups):
    lines = [f"# {SITE_TITLE}", "", _INTRO, "", "## Kategorie", ""]
    for category in ordered_categories(groups):
        count = len(groups[category])
        lines.append(
            f"- [{category}](categories/{category_filename(category)}) ({count})"
        )
    return "\n".join(lines) + "\n"


def render_category_page(category, recipes):
    ordered = sorted(recipes, key=recipe_sort_key)
    lines = [f"# {category}", "", f"Przepisy w tej kategorii: {len(ordered)}.", ""]
    for recipe in ordered:
        lines.append(f"- [{recipe.title}](../recipes/{recipe.slug}/index.md)")
    return "\n".join(lines) + "\n"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_site_build_pages.py -v`
Expected: PASS (5 tests)

- [ ] **Step 5: Commit**

```bash
git add site_build/pages.py tests/test_site_build_pages.py
git commit -m "feat: add site_build home, category, and footer rendering"
```

---

### Task 5: `nav.py` — generate `SUMMARY.md`

Emits the nested-list nav consumed by `mkdocs-literate-nav`, with each category page as the section index (Material `navigation.indexes`) and its recipes nested beneath.

**Files:**
- Create: `site_build/nav.py`
- Test: `tests/test_site_build_nav.py`

**Interfaces:**
- Consumes: `Recipe` (Task 2); `category_filename`, `ordered_categories`, `recipe_sort_key` (Task 3).
- Produces: `build_summary(groups: dict) -> str`

- [ ] **Step 1: Write the failing test**

Create `tests/test_site_build_nav.py`:
```python
from site_build.catalog import Recipe
from site_build.nav import build_summary


def _r(slug, title, categories):
    return Recipe(slug=slug, title=title, date=None,
                  categories=categories, source="", summary="")


def test_build_summary_nests_recipes_under_category_index():
    groups = {
        "Chleb na zakwasie": [_r("bajgle", "Bajgle", ["Chleb na zakwasie"])],
        "Dodatki": [_r("ajvar", "Ajvar", ["Dodatki"])],
    }
    summary = build_summary(groups)
    lines = summary.splitlines()
    assert lines[0] == "* [Strona główna](index.md)"
    assert "* [Chleb na zakwasie](categories/chleb-na-zakwasie.md)" in lines
    assert "    * [Bajgle](recipes/bajgle/index.md)" in lines
    # category order: zakwasie section appears before Dodatki section
    assert summary.index("chleb-na-zakwasie.md") < summary.index("dodatki.md")


def test_build_summary_lists_multicategory_recipe_under_each():
    r = _r("a", "A", ["Chleb na zakwasie", "Inne wypieki"])
    summary = build_summary({"Chleb na zakwasie": [r], "Inne wypieki": [r]})
    assert summary.count("recipes/a/index.md") == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_site_build_nav.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'site_build.nav'`

- [ ] **Step 3: Write the implementation**

Create `site_build/nav.py`:
```python
"""Generate SUMMARY.md consumed by mkdocs-literate-nav."""
from .categories import category_filename, ordered_categories, recipe_sort_key


def build_summary(groups):
    lines = ["* [Strona główna](index.md)"]
    for category in ordered_categories(groups):
        lines.append(f"* [{category}](categories/{category_filename(category)})")
        for recipe in sorted(groups[category], key=recipe_sort_key):
            lines.append(f"    * [{recipe.title}](recipes/{recipe.slug}/index.md)")
    return "\n".join(lines) + "\n"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_site_build_nav.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add site_build/nav.py tests/test_site_build_nav.py
git commit -m "feat: add site_build SUMMARY.md nav generation"
```

---

### Task 6: `build.py` + `__main__.py` — orchestration and CLI

Cleans `site_src/`, copies each recipe (with images), appends the footer, and writes the home page, category pages, and `SUMMARY.md`. Adds the `python -m site_build` entry point.

**Files:**
- Create: `site_build/build.py`
- Create: `site_build/__main__.py`
- Test: `tests/test_site_build_build.py`

**Interfaces:**
- Consumes: `load_catalog` (Task 2); `group_by_category`, `ordered_categories`, `category_filename` (Task 3); `render_home`, `render_category_page`, `source_footer` (Task 4); `build_summary` (Task 5).
- Produces:
  - `Config(recipes: Path = Path("recipes"), out: Path = Path("site_src"))`
  - `build(config: Config) -> dict` with keys `recipes`, `categories`
  - `build_config(argv) -> Config`, `main(argv=None)`

- [ ] **Step 1: Write the failing test**

Create `tests/test_site_build_build.py`:
```python
from pathlib import Path

from site_build.build import Config, build

MD = """---
source: http://x/bajgle/
date: 2013-04-04
---

# Bajgle

*Chleb, Chleb na zakwasie*

Opis przepisu.
"""


def _make_recipes(root):
    d = root / "bajgle"
    (d / "images").mkdir(parents=True)
    (d / "index.md").write_text(MD, encoding="utf-8")
    (d / "images" / "b1.jpg").write_bytes(b"\xff\xd8\xff")


def test_build_generates_tree_with_footer_and_nav(tmp_path):
    recipes = tmp_path / "recipes"
    recipes.mkdir()
    _make_recipes(recipes)
    out = tmp_path / "site_src"

    summary = build(Config(recipes=recipes, out=out))

    assert summary == {"recipes": 1, "categories": 1}
    # recipe copied with image preserved
    assert (out / "recipes" / "bajgle" / "images" / "b1.jpg").is_file()
    # footer appended to the copied recipe page
    page = (out / "recipes" / "bajgle" / "index.md").read_text(encoding="utf-8")
    assert "web.archive.org/web/20130404/" in page
    # home + category page + nav written
    assert (out / "index.md").is_file()
    assert (out / "categories" / "chleb-na-zakwasie.md").is_file()
    assert "recipes/bajgle/index.md" in (out / "SUMMARY.md").read_text(encoding="utf-8")


def test_build_is_idempotent_when_run_twice(tmp_path):
    recipes = tmp_path / "recipes"
    recipes.mkdir()
    _make_recipes(recipes)
    out = tmp_path / "site_src"
    build(Config(recipes=recipes, out=out))
    build(Config(recipes=recipes, out=out))  # must not raise on existing out/
    page = (out / "recipes" / "bajgle" / "index.md").read_text(encoding="utf-8")
    # footer appears exactly once, not duplicated by the second run
    assert page.count("Źródło:") == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_site_build_build.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'site_build.build'`

- [ ] **Step 3: Write the implementation**

Create `site_build/build.py`:
```python
"""Generate the MkDocs input tree (site_src/) from committed recipes/."""
import shutil
from dataclasses import dataclass
from pathlib import Path

from .catalog import load_catalog
from .categories import category_filename, group_by_category, ordered_categories
from .nav import build_summary
from .pages import render_category_page, render_home, source_footer


@dataclass
class Config:
    recipes: Path = Path("recipes")
    out: Path = Path("site_src")


def build(config):
    recipes = load_catalog(config.recipes)
    if config.out.exists():
        shutil.rmtree(config.out)
    (config.out / "categories").mkdir(parents=True)
    for recipe in recipes:
        dest = config.out / "recipes" / recipe.slug
        shutil.copytree(config.recipes / recipe.slug, dest)
        with (dest / "index.md").open("a", encoding="utf-8") as fh:
            fh.write(source_footer(recipe))
    groups = group_by_category(recipes)
    for category in ordered_categories(groups):
        page = render_category_page(category, groups[category])
        (config.out / "categories" / category_filename(category)).write_text(
            page, encoding="utf-8"
        )
    (config.out / "index.md").write_text(render_home(groups), encoding="utf-8")
    (config.out / "SUMMARY.md").write_text(build_summary(groups), encoding="utf-8")
    return {"recipes": len(recipes), "categories": len(groups)}
```

Create `site_build/__main__.py`:
```python
"""CLI entrypoint: python -m site_build [--recipes DIR] [--out DIR]."""
import argparse
from pathlib import Path

from .build import Config, build


def build_config(argv):
    parser = argparse.ArgumentParser(prog="site_build")
    parser.add_argument("--recipes", type=Path, default=Path("recipes"))
    parser.add_argument("--out", type=Path, default=Path("site_src"))
    args = parser.parse_args(argv)
    return Config(recipes=args.recipes, out=args.out)


def main(argv=None):
    config = build_config(argv)
    summary = build(config)
    print(
        f"Built {summary['recipes']} recipes across {summary['categories']} "
        f"categories into {config.out}/"
    )


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_site_build_build.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/python -m pytest -q`
Expected: PASS (all tests)

- [ ] **Step 6: Commit**

```bash
git add site_build/build.py site_build/__main__.py tests/test_site_build_build.py
git commit -m "feat: add site_build orchestration and CLI"
```

---

### Task 7: `mkdocs.yml` + real build verification

Adds the MkDocs Material config and verifies a real end-to-end build against the actual `recipes/` content.

**Files:**
- Create: `mkdocs.yml`

- [ ] **Step 1: Create `mkdocs.yml`**

```yaml
site_name: Przepis na chleb
site_description: Archiwum przepisów na chleb i domowe wypieki.
docs_dir: site_src
theme:
  name: material
  language: pl
  features:
    - navigation.indexes
    - navigation.sections
    - search.suggest
    - search.highlight
plugins:
  - search:
      lang: pl
  - literate-nav:
      nav_file: SUMMARY.md
markdown_extensions:
  - admonition
  - toc:
      permalink: true
```

- [ ] **Step 2: Generate the site input from real content**

Run: `.venv/bin/python -m site_build`
Expected: `Built 219 recipes across N categories into site_src/`

- [ ] **Step 3: Build the site and check for errors**

Run: `.venv/bin/mkdocs build --strict 2>&1 | tail -20`
Expected: build completes. If `--strict` fails only on "pages exist in docs directory but not in nav" for a recipe with no category, note it; the data has 0 such cases, so a clean build is expected. The built HTML lands in `site/`.

- [ ] **Step 4: Sanity-check the output**

Run: `test -f site/index.html && test -d site/recipes/bajgle && echo OK`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add mkdocs.yml
git commit -m "feat: add mkdocs material config for the recipe site"
```

---

### Task 8: Commit recipe content

Commits the 219 recipes (~154 MB) so GitHub Actions can build the site without re-scraping. This is a deliberately large, standalone commit.

**Files:**
- Add to git: `recipes/` (previously gitignored, un-ignored in Task 1)

- [ ] **Step 1: Confirm recipes/ is no longer ignored**

Run: `git check-ignore recipes/ ; echo "exit=$?"`
Expected: `exit=1` (not ignored). If it prints `recipes/` with `exit=0`, the `.gitignore` edit from Task 1 was not applied — fix that first.

- [ ] **Step 2: Stage and review size**

Run: `git add recipes/ && git status --short | wc -l && du -sh recipes`
Expected: ~220+ staged paths, ~154M.

- [ ] **Step 3: Commit**

```bash
git commit -m "feat: commit restored recipe content for static site build"
```

---

### Task 9: GitHub Actions deploy + README docs

Adds the Pages deploy workflow and documents the build/deploy + one-time repo setting.

**Files:**
- Create: `.github/workflows/deploy.yml`
- Modify: `README.md`

- [ ] **Step 1: Create the workflow**

Create `.github/workflows/deploy.yml`:
```yaml
name: Deploy site

on:
  push:
    branches: [master]
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: true

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -r requirements.txt
      - run: python -m site_build
      - run: mkdocs build --strict
      - uses: actions/upload-pages-artifact@v3
        with:
          path: site

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/deploy-pages@v4
        id: deployment
```

- [ ] **Step 2: Add a Website section to README.md**

Append this section to `README.md` (after the existing content):
```markdown
## Website (GitHub Pages)

The restored recipes are published as a static MkDocs site, built from the
committed `recipes/` markdown.

Build locally:

```bash
pip install -r requirements.txt
python -m site_build          # generate site_src/ from recipes/
mkdocs serve                  # preview at http://127.0.0.1:8000
mkdocs build                  # render static HTML into site/
```

Deployment is automatic: pushing to `master` runs
`.github/workflows/deploy.yml`, which builds the site and publishes it to
GitHub Pages.

**One-time setup:** in the repository's **Settings → Pages**, set the source to
**GitHub Actions**.
```

- [ ] **Step 3: Fix the stale `--out` default in the README options table**

In `README.md`, the `wayback_restore` options table row for `--out` currently reads `site`. Change its default cell from `site` to `wayback_site` so it matches the code.

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/deploy.yml README.md
git commit -m "feat: add github pages deploy workflow and website docs"
```

---

## Self-Review

**Spec coverage:**
- Commit `recipes/` → Task 8. ✓
- Category index pages → Tasks 3, 4 (pages), 5 (nav with `navigation.indexes`). ✓
- GitHub Actions deploy → Task 9. ✓
- Default `github.io` URL → no custom domain; Task 9 docs the Pages setting. ✓
- Rename `site/` → `wayback_site/`, free default output → Task 1; MkDocs uses default `site/` (Task 7). ✓
- Per-recipe Web Archive footer → Task 4 (`wayback_url`/`source_footer`), applied in Task 6. ✓
- `site_src/` (not `docs/`) input dir → Tasks 6, 7; `.gitignore` Task 1. ✓
- Polish UI / English code → enforced throughout; copy strings Polish, identifiers English. ✓
- pytest tests mirroring existing style → Tasks 2–6. ✓
- Update tool defaults + their two existing tests → Task 1. ✓

**Placeholder scan:** No TBD/TODO; every code step shows complete code; every command has expected output. ✓

**Type consistency:** `Recipe` fields (`slug, title, date, categories, source, summary`) are identical across Tasks 2–6. Helper names (`slugify`, `category_filename`, `normalize_categories`, `group_by_category`, `ordered_categories`, `recipe_sort_key`, `wayback_url`, `source_footer`, `render_home`, `render_category_page`, `build_summary`, `build`, `Config`) are used consistently between their defining task and every consumer. ✓

## Notes / assumptions

- The current data has 0 recipes without a category, so `mkdocs build --strict` should not warn about orphan pages. If future content adds an uncategorized recipe, either tag it or add an "Inne" fallback group in `group_by_category`.
- `site_url` is intentionally omitted from `mkdocs.yml`; relative links work on the project `*.github.io/<repo>/` path. It can be added later for sitemap/SEO once the final URL is known.
- The deploy workflow triggers on `master`; this work is on the `mkdocs-site` branch and will deploy once merged.
