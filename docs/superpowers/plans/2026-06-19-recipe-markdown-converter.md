# Recipe Markdown Converter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a separate Python CLI tool (`recipe_md`) that converts the recipe posts in the downloaded static `site/` tree into RecipeMD-flavored Markdown — one self-contained folder per recipe, fluff stripped, full-size photos copied alongside.

**Architecture:** A standalone package `recipe_md`, independent of `wayback_restore`, in the same focused-module style. Pure logic (discovery, extraction, image planning, rendering) is separated from I/O (file reads, image copies) so it is unit-testable without a real site. A `runner` orchestrates discover → extract → plan images → render → write; `__main__` is the CLI.

**Tech Stack:** Python 3.11+ (existing `.venv`), `beautifulsoup4`, `lxml` (already installed), `markdownify` (new), `pytest`. Dependencies installed with `uv`.

## Global Constraints

- Source tree: the `site/` directory produced by `wayback_restore` (default `site`, overridable via `--site`).
- Output: `recipes/` (default, overridable via `--out`), one folder per recipe: `recipes/<slug>/index.md` plus `recipes/<slug>/images/`.
- `--domain` is **required** (used to classify same-site image links and reconstruct source URLs).
- **Recipe posts only.** A page qualifies iff its path is `<slug>/index.html` (one segment, excluded slugs filtered) AND it has both a `.entry_meta` block and a non-empty `.entry-content`.
- **Taxonomy = category only**, scoped to `.entry_meta a[href*="/category/"]`. Never scrape page-wide `/tag/` links (those are a global sidebar widget).
- **Title** = `.entry-title` if present, else first `<h1>`, else `<title>` minus site suffix.
- **Date** = `.entry_meta time[datetime]` (`YYYY-MM-DD`) if present and valid, else omitted.
- **Content images** = `<img>` resolving to a same-site `wp-content/uploads/` file. Prefer full-size: anchor-`href` upload if it exists, else the `-WxH`-suffix-stripped original if it exists, else the displayed image. Non-content images are dropped.
- Output is **RecipeMD-flavored**: YAML frontmatter (`source`, `date`), then `# Title`, then `*Category*` (italic), then the prose body. No fabricated ingredient/yield structure.
- Use `uv pip install` (the `.venv` already exists). Tests run with `.venv/bin/python -m pytest`.
- All internal path handling is posix-style; the converter never writes outside `--out`.

---

## File Structure

```
recipe_md/
  __init__.py          # package marker
  discover.py          # find convertible recipe-post pages under site/
  extract.py           # one page -> RecipeRecord (title/date/categories/source/cleaned content)
  images.py            # resolve/select content photos, plan + copy, rewrite refs
  render.py            # RecipeRecord -> RecipeMD-flavored Markdown
  runner.py            # orchestration: discover -> extract -> images -> render -> write
  __main__.py          # argparse CLI
tests/
  test_recipe_discover.py
  test_recipe_extract.py
  test_recipe_images.py
  test_recipe_render.py
  test_recipe_runner.py
  test_recipe_cli.py
```

(Test files are prefixed `test_recipe_` to avoid clashing with the existing `wayback_restore` tests in the same `tests/` directory.)

---

## Task 1: Scaffold package and dependency

**Files:**
- Modify: `requirements.txt`
- Create: `recipe_md/__init__.py`
- Create: `tests/test_recipe_smoke.py`

**Interfaces:**
- Consumes: nothing.
- Produces: importable `recipe_md` package; `markdownify` available.

- [ ] **Step 1: Add `markdownify` to `requirements.txt`**

Append one line so the file reads (order otherwise unchanged):

```
requests
beautifulsoup4
lxml
pytest
markdownify
```

- [ ] **Step 2: Install it**

Run: `uv pip install -r requirements.txt`
Expected: `markdownify` (and its `beautifulsoup4` dep, already present) installed into `.venv`.

- [ ] **Step 3: Create the package marker**

`recipe_md/__init__.py`:

```python
"""Convert downloaded static recipe posts into RecipeMD-flavored Markdown."""
```

- [ ] **Step 4: Create a smoke test**

`tests/test_recipe_smoke.py`:

```python
def test_recipe_package_imports():
    import recipe_md

    assert recipe_md.__doc__


def test_markdownify_available():
    from markdownify import markdownify

    assert markdownify("<b>hi</b>").strip() == "**hi**"
```

- [ ] **Step 5: Run the smoke test**

Run: `.venv/bin/python -m pytest tests/test_recipe_smoke.py -v`
Expected: PASS (2 passed).

- [ ] **Step 6: Commit**

```bash
git add requirements.txt recipe_md/__init__.py tests/test_recipe_smoke.py
git commit -m "chore: scaffold recipe_md package and add markdownify"
```

---

## Task 2: Discovery

**Files:**
- Create: `recipe_md/discover.py`
- Test: `tests/test_recipe_discover.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `path_is_candidate(rel_path: str) -> bool` — true for `<slug>/index.html` with a non-excluded, non-numeric, non-`@` slug.
  - `is_single_post(html: str) -> bool` — true iff the page has both `.entry_meta` and a non-empty `.entry-content`.
  - `find_posts(site_root: pathlib.Path) -> list[str]` — sorted list of `<slug>/index.html` rel-paths that are convertible recipe posts.
  - `EXCLUDE_SLUGS: set[str]`.

- [ ] **Step 1: Write the failing test**

`tests/test_recipe_discover.py`:

```python
from pathlib import Path

from recipe_md.discover import path_is_candidate, is_single_post, find_posts


def test_path_is_candidate_accepts_slug_index():
    assert path_is_candidate("bagietki/index.html") is True


def test_path_is_candidate_rejects_listings_and_assets():
    assert path_is_candidate("index.html") is False              # homepage, no slug dir
    assert path_is_candidate("2013/index.html") is False         # numeric (archive year)
    assert path_is_candidate("category/index.html") is False     # excluded slug
    assert path_is_candidate("tag/index.html") is False
    assert path_is_candidate("2013/02/index.html") is False      # two segments
    assert path_is_candidate("index@p=12.html") is False         # query file
    assert path_is_candidate("bagietki/foo.html") is False       # not index.html


POST_HTML = """
<html><body class="single">
  <h1>Bagietki</h1>
  <div class="entry_meta"><span class="categories">
    <a href="/category/inne-wypieki/">Inne wypieki</a></span>
    <time datetime="2013-02-20">20 lutego 2013</time></div>
  <div class="entry-content"><p>Wymieszać mąkę.</p></div>
</body></html>
"""

LISTING_HTML = "<html><body class='archive'><div class='posts'>list</div></body></html>"


def test_is_single_post_true_for_post():
    assert is_single_post(POST_HTML) is True


def test_is_single_post_false_for_listing():
    assert is_single_post(LISTING_HTML) is False


def test_find_posts_filters_tree(tmp_path):
    site = tmp_path / "site"
    (site / "bagietki").mkdir(parents=True)
    (site / "bagietki" / "index.html").write_text(POST_HTML, encoding="utf-8")
    (site / "2013" / "02").mkdir(parents=True)
    (site / "2013" / "02" / "index.html").write_text(LISTING_HTML, encoding="utf-8")
    (site / "category").mkdir()
    (site / "category" / "index.html").write_text(LISTING_HTML, encoding="utf-8")
    assert find_posts(site) == ["bagietki/index.html"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_recipe_discover.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'recipe_md.discover'`.

- [ ] **Step 3: Write the implementation**

`recipe_md/discover.py`:

```python
"""Find convertible recipe-post pages in the downloaded site tree."""
from bs4 import BeautifulSoup

EXCLUDE_SLUGS = {
    "category", "tag", "author", "page", "comments", "feed",
    "wp-content", "wp-includes", "_external",
}


def path_is_candidate(rel_path):
    parts = rel_path.split("/")
    if len(parts) != 2 or parts[1] != "index.html":
        return False
    slug = parts[0]
    if not slug or slug in EXCLUDE_SLUGS or slug.isdigit() or "@" in slug:
        return False
    return True


def is_single_post(html):
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one(".entry-content")
    return (
        soup.select_one(".entry_meta") is not None
        and content is not None
        and bool(content.get_text(strip=True))
    )


def find_posts(site_root):
    posts = []
    for path in sorted(site_root.glob("*/index.html")):
        rel = f"{path.parent.name}/index.html"
        if not path_is_candidate(rel):
            continue
        html = path.read_text(encoding="utf-8", errors="replace")
        if is_single_post(html):
            posts.append(rel)
    return posts
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_recipe_discover.py -v`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add recipe_md/discover.py tests/test_recipe_discover.py
git commit -m "feat: add recipe-post discovery"
```

---

## Task 3: Extraction

**Files:**
- Create: `recipe_md/extract.py`
- Test: `tests/test_recipe_extract.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `RecipeRecord` dataclass: `slug: str`, `title: str`, `date: str | None`, `categories: list[str]`, `source: str`, `content_html: str` (the cleaned inner HTML of `.entry-content`).
  - `extract_record(html: str, slug: str, source: str) -> RecipeRecord | None` — returns `None` if no non-empty `.entry-content`.

- [ ] **Step 1: Write the failing test**

`tests/test_recipe_extract.py`:

```python
from recipe_md.extract import RecipeRecord, extract_record

POST_HTML = """
<html><body>
  <h1>Bagietki</h1>
  <div class="entry_meta">
    Zamieszczony w kategorii:
    <span class="categories"><a href="/category/inne-wypieki/">Inne wypieki</a></span>
    <time datetime="2013-02-20">20 lutego 2013</time>
  </div>
  <div class="entry-content">
    <p>Wymieszać mąkę z wodą.</p>
    <div class="sharedaddy">SHARE THIS</div>
    <script>tracking()</script>
    <p>Piec 20 minut.</p>
  </div>
  <aside id="sidebar_content">
    <section class="widget_taxonomy_list_widget">
      <a href="/tag/drozdze/">drożdże</a>
    </section>
    <time datetime="2018-04-21">21 kwietnia 2018</time>
  </aside>
</body></html>
"""


def test_extract_basic_fields():
    rec = extract_record(POST_HTML, "bagietki", "https://x.test/bagietki/")
    assert rec.slug == "bagietki"
    assert rec.title == "Bagietki"
    assert rec.date == "2013-02-20"               # from .entry_meta, NOT the sidebar time
    assert rec.categories == ["Inne wypieki"]     # category only, not the /tag/ widget
    assert rec.source == "https://x.test/bagietki/"


def test_extract_cleans_fluff_from_content():
    rec = extract_record(POST_HTML, "bagietki", "src")
    assert "Wymieszać mąkę" in rec.content_html
    assert "Piec 20 minut" in rec.content_html
    assert "SHARE THIS" not in rec.content_html    # sharedaddy removed
    assert "tracking" not in rec.content_html       # script removed


def test_extract_returns_none_without_content():
    html = "<html><body><div class='entry_meta'>x</div></body></html>"
    assert extract_record(html, "x", "src") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_recipe_extract.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'recipe_md.extract'`.

- [ ] **Step 3: Write the implementation**

`recipe_md/extract.py`:

```python
"""Parse one recipe-post page into a RecipeRecord."""
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

_NOISE_TAGS = ["script", "style", "iframe", "noscript", "form"]
_NOISE_HINTS = [
    "share", "sharedaddy", "addtoany", "social", "related",
    "jp-relatedposts", "post-nav", "author-bio", "print", "email",
]
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass
class RecipeRecord:
    slug: str
    title: str
    date: str | None
    categories: list[str]
    source: str
    content_html: str


def _clean(content):
    for tag in content.find_all(_NOISE_TAGS):
        tag.decompose()
    for el in content.find_all(True):
        ident = (" ".join(el.get("class", [])) + " " + (el.get("id") or "")).lower()
        if any(hint in ident for hint in _NOISE_HINTS):
            el.decompose()
    return content


def _title(soup):
    el = soup.select_one(".entry-title")
    if el and el.get_text(strip=True):
        return el.get_text(strip=True)
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        return h1.get_text(strip=True)
    title = soup.find("title")
    if title:
        return re.split(r"\s[-|]\s", title.get_text(strip=True))[0].strip()
    return ""


def _date(soup):
    el = soup.select_one(".entry_meta time[datetime]")
    if el:
        value = (el.get("datetime") or "")[:10]
        if _DATE_RE.fullmatch(value):
            return value
    return None


def _categories(soup):
    meta = soup.select_one(".entry_meta")
    if meta is None:
        return []
    out = []
    for a in meta.select('a[href*="/category/"]'):
        text = a.get_text(strip=True)
        if text and text not in out:
            out.append(text)
    return out


def extract_record(html, slug, source):
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one(".entry-content")
    if content is None or not content.get_text(strip=True):
        return None
    _clean(content)
    return RecipeRecord(
        slug=slug,
        title=_title(soup),
        date=_date(soup),
        categories=_categories(soup),
        source=source,
        content_html=content.decode_contents(),
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_recipe_extract.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add recipe_md/extract.py tests/test_recipe_extract.py
git commit -m "feat: add recipe-post extraction"
```

---

## Task 4: Image planning and copying

**Files:**
- Create: `recipe_md/images.py`
- Test: `tests/test_recipe_images.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `plan_images(content_html: str, page_rel_dir: str, domain: str, exists: Callable[[str], bool]) -> tuple[str, list[tuple[str, str]]]` — returns `(rewritten_html, plans)` where each plan is `(site_relative_source_path, dest_filename)`. Drops non-content `<img>`, rewrites kept ones to `images/<dest>`, unwraps their full-size anchors. `exists(site_rel_path) -> bool` tells whether a candidate file is present (injected for testability).
  - `copy_images(plans: list[tuple[str, str]], site_root: pathlib.Path, out_images_dir: pathlib.Path) -> list[str]` — copies each source into `out_images_dir/<dest>`; returns warning strings for missing sources.

- [ ] **Step 1: Write the failing test**

`tests/test_recipe_images.py`:

```python
from pathlib import Path

from recipe_md.images import plan_images, copy_images

D = "przepisnachleb.pl"

# Thumbnail <img> wrapped in an <a> to the full-size; plus a theme image that must be dropped.
CONTENT = """
<p>tekst</p>
<a href="../wp-content/uploads/2013/02/bagietki_1.jpg">
  <img src="../wp-content/uploads/2013/02/bagietki_1-150x150.jpg" alt="Bagietki"/></a>
<img src="../wp-content/themes/striking/images/social/email_16.png" alt="Email"/>
"""


def test_plan_prefers_fullsize_and_drops_theme_image():
    # full-size exists, so it should be chosen; thumbnail and theme image should not appear.
    existing = {"wp-content/uploads/2013/02/bagietki_1.jpg"}
    html, plans = plan_images(CONTENT, "bagietki", D, lambda r: r in existing)
    assert plans == [("wp-content/uploads/2013/02/bagietki_1.jpg", "bagietki_1.jpg")]
    assert 'src="images/bagietki_1.jpg"' in html
    assert "email_16" not in html            # theme image dropped
    assert "150x150" not in html             # thumbnail replaced by full-size
    assert "<a" not in html                  # full-size anchor unwrapped


def test_plan_falls_back_to_displayed_when_fullsize_absent():
    # neither the anchor target nor a stripped original exists -> keep displayed image
    html, plans = plan_images(
        '<img src="../wp-content/uploads/x-150x150.jpg" alt="x"/>',
        "slug", D, lambda r: False,
    )
    assert plans == [("wp-content/uploads/x-150x150.jpg", "x-150x150.jpg")]
    assert 'src="images/x-150x150.jpg"' in html


def test_copy_images_copies_and_warns(tmp_path):
    site = tmp_path / "site"
    (site / "wp-content" / "uploads").mkdir(parents=True)
    (site / "wp-content" / "uploads" / "a.jpg").write_bytes(b"JPEG")
    out = tmp_path / "recipes" / "slug" / "images"
    warnings = copy_images(
        [("wp-content/uploads/a.jpg", "a.jpg"),
         ("wp-content/uploads/missing.jpg", "missing.jpg")],
        site, out,
    )
    assert (out / "a.jpg").read_bytes() == b"JPEG"
    assert len(warnings) == 1 and "missing.jpg" in warnings[0]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_recipe_images.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'recipe_md.images'`.

- [ ] **Step 3: Write the implementation**

`recipe_md/images.py`:

```python
"""Select recipe photos, plan their copy, and rewrite content image references."""
import posixpath
import re
import shutil
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

_UPLOADS_PREFIX = "wp-content/uploads/"
_DIM_SUFFIX = re.compile(r"-\d+x\d+(?=\.\w+$)")


def _to_site_rel(url, page_rel_dir, domain):
    """Map an img/anchor URL to a site-root-relative path, or None if off-site."""
    parts = urlsplit(url)
    host = parts.netloc.split("@")[-1].split(":")[0].lower()
    if host:  # absolute or protocol-relative
        if host not in (domain.lower(), "www." + domain.lower()):
            return None
        return parts.path.lstrip("/")
    if parts.scheme:  # data:, mailto:, etc.
        return None
    if not parts.path:
        return None
    resolved = posixpath.normpath(posixpath.join(page_rel_dir, parts.path)).lstrip("/")
    if resolved.startswith(".."):
        return None
    return resolved


def _content_source(img, page_rel_dir, domain, exists):
    """Best site-relative source file for a content <img>, or None if not a content photo."""
    rel = _to_site_rel(img.get("src", ""), page_rel_dir, domain)
    if not rel or not rel.startswith(_UPLOADS_PREFIX):
        return None
    anchor = img.find_parent("a")
    if anchor and anchor.get("href"):
        cand = _to_site_rel(anchor["href"], page_rel_dir, domain)
        if cand and cand.startswith(_UPLOADS_PREFIX) and exists(cand):
            return cand
    stripped = _DIM_SUFFIX.sub("", rel)
    if stripped != rel and exists(stripped):
        return stripped
    return rel


def _dest_name(source_rel, used):
    base = posixpath.basename(source_rel)
    name = base
    counter = 1
    while name in used and used[name] != source_rel:
        stem, dot, ext = base.rpartition(".")
        name = f"{stem}-{counter}.{ext}" if dot else f"{base}-{counter}"
        counter += 1
    used[name] = source_rel
    return name


def plan_images(content_html, page_rel_dir, domain, exists):
    soup = BeautifulSoup(content_html, "lxml")
    plans = []
    used = {}
    for img in list(soup.find_all("img")):
        source = _content_source(img, page_rel_dir, domain, exists)
        if source is None:
            anchor = img.find_parent("a")
            img.decompose()
            if anchor is not None and anchor.find(True) is None:
                anchor.decompose()
            continue
        dest = _dest_name(source, used)
        if (source, dest) not in plans:
            plans.append((source, dest))
        img["src"] = f"images/{dest}"
        for attr in ("srcset", "sizes", "width", "height", "data-src"):
            if img.has_attr(attr):
                del img[attr]
        anchor = img.find_parent("a")
        if anchor is not None and anchor.get("href") \
                and _to_site_rel(anchor["href"], page_rel_dir, domain):
            anchor.replace_with(img)
    container = soup.body or soup
    rewritten = "".join(str(child) for child in container.children)
    return rewritten, plans


def copy_images(plans, site_root, out_images_dir):
    warnings = []
    copied = set()
    for source_rel, dest in plans:
        if dest in copied:
            continue
        copied.add(dest)
        src = site_root / source_rel
        if not src.is_file():
            warnings.append(f"missing image: {source_rel}")
            continue
        out_images_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out_images_dir / dest)
    return warnings
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_recipe_images.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add recipe_md/images.py tests/test_recipe_images.py
git commit -m "feat: add content-image planning and copying"
```

---

## Task 5: Rendering

**Files:**
- Create: `recipe_md/render.py`
- Test: `tests/test_recipe_render.py`

**Interfaces:**
- Consumes: `RecipeRecord` from `recipe_md.extract`.
- Produces:
  - `to_markdown(record: RecipeRecord) -> str` — RecipeMD-flavored Markdown: YAML frontmatter (`source`, and `date` if set), `# Title`, `*cat, cat*` line if categories, then the body via `markdownify`.

- [ ] **Step 1: Write the failing test**

`tests/test_recipe_render.py`:

```python
from recipe_md.extract import RecipeRecord
from recipe_md.render import to_markdown


def _record(**kw):
    base = dict(slug="bagietki", title="Bagietki", date="2013-02-20",
                categories=["Inne wypieki"], source="https://x.test/bagietki/",
                content_html="<p>Wymieszać mąkę.</p><img src='images/b1.jpg' alt='Bagietki'/>")
    base.update(kw)
    return RecipeRecord(**base)


def test_render_has_frontmatter_title_and_tags():
    md = to_markdown(_record())
    assert md.startswith("---\n")
    assert "source: https://x.test/bagietki/" in md
    assert "date: 2013-02-20" in md
    assert "\n# Bagietki\n" in md
    assert "*Inne wypieki*" in md


def test_render_converts_body_and_keeps_image():
    md = to_markdown(_record())
    assert "Wymieszać mąkę." in md
    assert "![Bagietki](images/b1.jpg)" in md


def test_render_omits_missing_date_and_empty_categories():
    md = to_markdown(_record(date=None, categories=[]))
    assert "date:" not in md
    # no italic tag line when there are no categories
    assert "\n*" not in md
    assert md.endswith("\n")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_recipe_render.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'recipe_md.render'`.

- [ ] **Step 3: Write the implementation**

`recipe_md/render.py`:

```python
"""Render a RecipeRecord as RecipeMD-flavored Markdown."""
from markdownify import markdownify


def _frontmatter(record):
    lines = ["---", f"source: {record.source}"]
    if record.date:
        lines.append(f"date: {record.date}")
    lines.append("---")
    return "\n".join(lines)


def to_markdown(record):
    parts = [_frontmatter(record), "", f"# {record.title}", ""]
    if record.categories:
        parts.append("*" + ", ".join(record.categories) + "*")
        parts.append("")
    body = markdownify(record.content_html, heading_style="ATX",
                       strip=["script", "style"]).strip()
    parts.append(body)
    return "\n".join(parts).rstrip() + "\n"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_recipe_render.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add recipe_md/render.py tests/test_recipe_render.py
git commit -m "feat: add RecipeMD-flavored rendering"
```

---

## Task 6: Orchestration runner

**Files:**
- Create: `recipe_md/runner.py`
- Test: `tests/test_recipe_runner.py`

**Interfaces:**
- Consumes: `find_posts` (`discover`), `extract_record` (`extract`), `plan_images`/`copy_images` (`images`), `to_markdown` (`render`).
- Produces:
  - `Config` dataclass: `site: pathlib.Path`, `out: pathlib.Path`, `domain: str`, `limit: int | None = None`.
  - `source_map(site_root: pathlib.Path) -> dict[str, str]` — maps `manifest.json` `path` → original URL (empty dict if no manifest).
  - `convert_one(site_root, rel_path, out, domain, sources) -> list[str] | None` — writes `out/<slug>/index.md` and images; returns warnings, or `None` if the page yielded no record.
  - `run(config: Config) -> dict` — `{"converted": int, "skipped": int, "warnings": list[str]}`.

- [ ] **Step 1: Write the failing test**

`tests/test_recipe_runner.py`:

```python
import json
from pathlib import Path

from recipe_md.runner import Config, source_map, convert_one, run

POST_HTML = """
<html><body>
  <h1>Bagietki</h1>
  <div class="entry_meta">
    <span class="categories"><a href="/category/inne-wypieki/">Inne wypieki</a></span>
    <time datetime="2013-02-20">20 lutego 2013</time>
  </div>
  <div class="entry-content">
    <p>Wymieszać mąkę.</p>
    <a href="wp-content/uploads/bagietki.jpg">
      <img src="wp-content/uploads/bagietki-150x150.jpg" alt="Bagietki"/></a>
  </div>
</body></html>
"""


def _make_site(tmp_path):
    site = tmp_path / "site"
    (site / "bagietki").mkdir(parents=True)
    (site / "bagietki" / "index.html").write_text(POST_HTML, encoding="utf-8")
    up = site / "wp-content" / "uploads"
    up.mkdir(parents=True)
    (up / "bagietki.jpg").write_bytes(b"FULLSIZE")          # full-size original
    (up / "bagietki-150x150.jpg").write_bytes(b"THUMB")
    return site


def test_source_map_reads_manifest(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "manifest.json").write_text(json.dumps({
        "http://przepisnachleb.pl/bagietki/": {"status": "ok", "path": "bagietki/index.html"},
    }), encoding="utf-8")
    assert source_map(site)["bagietki/index.html"] == "http://przepisnachleb.pl/bagietki/"


def test_run_converts_post_with_fullsize_image(tmp_path):
    site = _make_site(tmp_path)
    out = tmp_path / "recipes"
    summary = run(Config(site=site, out=out, domain="przepisnachleb.pl"))

    assert summary["converted"] == 1
    md = (out / "bagietki" / "index.md").read_text(encoding="utf-8")
    assert "# Bagietki" in md
    assert "*Inne wypieki*" in md
    assert "![Bagietki](images/bagietki.jpg)" in md           # full-size, rewritten
    # the copied image is the full-size original, not the thumbnail
    assert (out / "bagietki" / "images" / "bagietki.jpg").read_bytes() == b"FULLSIZE"


def test_run_reconstructs_source_without_manifest(tmp_path):
    site = _make_site(tmp_path)
    out = tmp_path / "recipes"
    run(Config(site=site, out=out, domain="przepisnachleb.pl"))
    md = (out / "bagietki" / "index.md").read_text(encoding="utf-8")
    assert "source: https://przepisnachleb.pl/bagietki/" in md
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_recipe_runner.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'recipe_md.runner'`.

- [ ] **Step 3: Write the implementation**

`recipe_md/runner.py`:

```python
"""Orchestrate discovery, extraction, image handling, and writing."""
import json
import posixpath
from dataclasses import dataclass
from pathlib import Path

from .discover import find_posts
from .extract import extract_record
from .images import plan_images, copy_images
from .render import to_markdown


@dataclass
class Config:
    site: Path
    out: Path
    domain: str
    limit: int | None = None


def source_map(site_root):
    manifest = site_root / "manifest.json"
    if not manifest.is_file():
        return {}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return {
        entry["path"]: url
        for url, entry in data.items()
        if isinstance(entry, dict) and "path" in entry
    }


def convert_one(site_root, rel_path, out, domain, sources):
    html = (site_root / rel_path).read_text(encoding="utf-8", errors="replace")
    slug = rel_path.split("/")[0]
    source = sources.get(rel_path) or f"https://{domain}/{slug}/"
    record = extract_record(html, slug, source)
    if record is None:
        return None
    page_rel_dir = posixpath.dirname(rel_path)
    rewritten, plans = plan_images(
        record.content_html, page_rel_dir, domain,
        lambda rel: (site_root / rel).is_file(),
    )
    record.content_html = rewritten
    recipe_dir = out / slug
    recipe_dir.mkdir(parents=True, exist_ok=True)
    warnings = copy_images(plans, site_root, recipe_dir / "images")
    (recipe_dir / "index.md").write_text(to_markdown(record), encoding="utf-8")
    return warnings


def run(config):
    sources = source_map(config.site)
    posts = find_posts(config.site)
    if config.limit is not None:
        posts = posts[:config.limit]
    converted = 0
    skipped = 0
    warnings = []
    for rel in posts:
        result = convert_one(config.site, rel, config.out, config.domain, sources)
        if result is None:
            skipped += 1
        else:
            converted += 1
            warnings.extend(result)
    return {"converted": converted, "skipped": skipped, "warnings": warnings}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_recipe_runner.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add recipe_md/runner.py tests/test_recipe_runner.py
git commit -m "feat: add recipe conversion orchestration"
```

---

## Task 7: CLI entrypoint

**Files:**
- Create: `recipe_md/__main__.py`
- Test: `tests/test_recipe_cli.py`

**Interfaces:**
- Consumes: `Config`, `run` (`runner`).
- Produces:
  - `build_config(argv: list[str]) -> Config` — argparse; `--site` (default `site`), `--out` (default `recipes`), `--domain` (required), `--limit` (default `None`).
  - `main(argv=None)` — builds config, runs, prints a summary.

- [ ] **Step 1: Write the failing test**

`tests/test_recipe_cli.py`:

```python
from pathlib import Path

import pytest

from recipe_md.__main__ import build_config


def test_build_config_defaults():
    cfg = build_config(["--domain", "example.com"])
    assert cfg.site == Path("site")
    assert cfg.out == Path("recipes")
    assert cfg.domain == "example.com"
    assert cfg.limit is None


def test_build_config_overrides():
    cfg = build_config(["--domain", "x.com", "--site", "dump",
                        "--out", "md", "--limit", "5"])
    assert cfg.site == Path("dump")
    assert cfg.out == Path("md")
    assert cfg.limit == 5


def test_domain_is_required():
    with pytest.raises(SystemExit):
        build_config([])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_recipe_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'recipe_md.__main__'`.

- [ ] **Step 3: Write the implementation**

`recipe_md/__main__.py`:

```python
"""Command-line entrypoint: python -m recipe_md --domain <domain> [options]."""
import argparse
from pathlib import Path

from .runner import Config, run


def build_config(argv):
    parser = argparse.ArgumentParser(prog="recipe_md")
    parser.add_argument("--site", type=Path, default=Path("site"))
    parser.add_argument("--out", type=Path, default=Path("recipes"))
    parser.add_argument("--domain", required=True)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args(argv)
    return Config(site=args.site, out=args.out, domain=args.domain, limit=args.limit)


def main(argv=None):
    config = build_config(argv)
    summary = run(config)
    print(
        f"Converted {summary['converted']} recipes, skipped {summary['skipped']}. "
        f"{len(summary['warnings'])} image warnings. Output in {config.out}/"
    )
    for warning in summary["warnings"]:
        print(f"  ! {warning}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/bin/python -m pytest tests/test_recipe_cli.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Run the full test suite**

Run: `.venv/bin/python -m pytest`
Expected: PASS (all `recipe_md` tests plus the pre-existing `wayback_restore` tests).

- [ ] **Step 6: Live smoke test against the downloaded site**

Run: `.venv/bin/python -m recipe_md --domain przepisnachleb.pl --site site --out /tmp/recipes-smoke --limit 5`
Expected: prints `Converted 5 recipes, skipped 0. …`; `/tmp/recipes-smoke/<slug>/index.md` files exist with frontmatter, an H1 title, an italic category line, prose, and `images/` containing real photos. Open one `.md` to eyeball fluff removal and image quality (full-size, not 150×150).

- [ ] **Step 7: Commit**

```bash
git add recipe_md/__main__.py tests/test_recipe_cli.py
git commit -m "feat: add recipe_md CLI entrypoint"
```

---

## Self-Review Notes

- **Spec coverage:** discovery/posts-only → Task 2; extraction of title/date/category-only/cleaned content → Task 3; full-size image selection + copy + rewrite → Task 4; RecipeMD-flavored output (frontmatter, H1, italic category, prose body) → Task 5; per-recipe folder layout, manifest source lookup, orchestration → Task 6; required `--domain` CLI + smoke test → Task 7.
- **Sidebar-widget trap avoided:** category extraction is scoped to `.entry_meta` (Task 3), and the discovery/extraction tests explicitly assert the `/tag/` sidebar and sidebar `<time>` are ignored.
- **Type consistency:** `RecipeRecord` fields are fixed in Task 3 and consumed unchanged in Tasks 5–6. `plan_images` returns `(str, list[tuple[str, str]])` (Task 4) and is consumed that way in Task 6. `exists` is always `Callable[[str], bool]` over site-root-relative paths. `source_map` keys are rel-paths like `<slug>/index.html`, matching `find_posts` output and `convert_one`'s `rel_path`.
- **Independence:** `recipe_md` imports nothing from `wayback_restore`; it only reads the `site/` tree and optional `manifest.json` as data.
```
