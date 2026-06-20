# MkDocs static site for przepisnachleb → GitHub Pages

**Date:** 2026-06-20
**Status:** Approved design
**Branch:** `mkdocs-site`

## Goal

Publish the 219 restored recipes as a fast, browsable static site on GitHub
Pages, built from the clean markdown in `recipes/` (not the raw Wayback HTML in
`site/`). The site is in **Polish**; all code and git commits are in **English**.

## Decisions (settled during brainstorming)

| Question | Decision |
|----------|----------|
| Content source for the build | Commit `recipes/` to git; CI builds from it. |
| Navigation | Category index pages (landing page per category + per-recipe pages nested under it). |
| Deploy | GitHub Actions on push to the main branch. |
| URL | Default `*.github.io` project URL (custom domain can come later). |
| Output dir collision | Rename existing Wayback dump `site/` → `wayback_site/`; MkDocs keeps its default `site/` output. |
| Per-recipe attribution | Footer linking the original page via its Web Archive capture. |

## Content facts

- 219 recipes at `recipes/<slug>/index.md`, each with an adjacent `images/` dir.
  Total ~154 MB, 739 images.
- Frontmatter: `source` (original URL, e.g. `http://przepisnachleb.pl:80/bajgle/`)
  and optional `date` (`YYYY-MM-DD`). Title is the H1; the first italic line is
  the category line.
- Categories (comma-separated; a recipe may have several):
  `Dodatki` (73), `Inne wypieki` (63), `Chleb na zakwasie` (41),
  `Chleb na drożdżach` (36), plus a few tagged with a generic `Chleb`.
  Every recipe has a category line (0 missing).

## Architecture

The recipe markdown is the single source of truth. A small Python package
generates MkDocs input from it; MkDocs Material builds; GitHub Actions deploys.
Everything generated is gitignored.

```
recipes/<slug>/index.md + images/   source content (committed, Polish)
        │
        ▼  python -m site_build         (new package, English code)
site_src/                              generated MkDocs input (gitignored)
  index.md            home (Polish UI strings)
  categories/<cat>.md one landing page per category
  recipes/<slug>/...  recipe md + images, copied in (relative image links preserved)
  SUMMARY.md          generated nav (consumed by mkdocs-literate-nav)
        │
        ▼  mkdocs build
site/                                  built HTML (gitignored, MkDocs default)
        │
        ▼  .github/workflows/deploy.yml on push → GitHub Pages
```

A generator package (rather than doing everything with MkDocs plugins) mirrors
the existing `recipe_md` package, stays plain readable Python, and is
unit-testable like the rest of the codebase. One lightweight plugin,
`mkdocs-literate-nav`, consumes the generated `SUMMARY.md` so the hand-written
`mkdocs.yml` never needs regenerating.

> Note: MkDocs input lives in a dedicated `site_src/` dir, **not** `docs/`. The
> repo's `docs/` already holds `docs/superpowers/` specs; keeping the generated
> site input separate avoids MkDocs ever ingesting the specs as pages.

## Components: the `site_build` package (English code)

- **`catalog.py`** — scan `recipes/`, parse each file's frontmatter (`source`,
  `date`) and the italic category line into a `Recipe(slug, title,
  categories: list[str], date, source, summary)`. Categories split on commas
  and trimmed; a recipe can belong to several. `summary` is the first body
  paragraph after the category line.
- **`pages.py`** — render the Polish home page and one index page per category
  (heading + short intro + alphabetical, Polish-locale-sorted list of recipe
  links). Also renders the per-recipe **source footer** appended to each copied
  recipe page.
- **`nav.py`** — build `SUMMARY.md`: each category section starts with its
  landing page (Material `navigation.indexes`), then its recipes; a
  multi-category recipe is listed under each of its categories.
- **`build.py` / `__main__.py`** — orchestration: clean `site_src/`, copy recipe
  folders into `site_src/recipes/<slug>/` (preserving `images/`), append the
  source footer, write generated pages and `SUMMARY.md`. Entry point
  `python -m site_build`.

### Source footer

For each recipe, append a Polish footer linking the Web Archive capture:

- If `date` present: `https://web.archive.org/web/<YYYYMMDD>/<source>`
  (date stripped to digits).
- Else: link the plain `source` URL.

Example: `---\n\n*Źródło: [oryginalny przepis (Web Archive)](<url>)*`

## MkDocs config (`mkdocs.yml`)

- `theme: material`, `language: pl`.
- `site_name: "Przepis na chleb"`.
- `docs_dir: site_src`, default `site_dir: site` (now free after the rename).
- Plugins: `search` (Polish), `literate-nav` (reads `docs/SUMMARY.md`).
- Material features: `navigation.indexes`, `navigation.sections`,
  `search.suggest`.
- All UI-visible strings are Polish; all Python identifiers/comments are English.

## Deploy (`.github/workflows/deploy.yml`)

On push to the main branch:
checkout → setup Python → `pip install -r requirements.txt` →
`python -m site_build` → `mkdocs build` → upload `site/` via
`actions/upload-pages-artifact` + `actions/deploy-pages`. Standard Pages
permissions (`pages: write`, `id-token: write`).

One-time manual step (documented in README): set the repo's Pages source to
"GitHub Actions".

## Testing (pytest, matching existing style)

- `catalog`: frontmatter parsing, category-line parsing, multi-category split,
  summary extraction.
- `pages`: category grouping, Polish-locale sort order, footer URL construction
  (with date, without date).
- `nav`: a multi-category recipe appears under each section; no orphan pages.
- Smoke: `python -m site_build` produces a `site_src/` tree that `mkdocs build`
  accepts without errors.

## Repo housekeeping

- **Rename** `site/` → `wayback_site/` on disk; update `wayback_restore`'s
  `--out` default from `site` to `wayback_site` and the README accordingly, so a
  future restore run no longer collides with the MkDocs output.
- **`.gitignore`:** remove `recipes/` (now committed); keep `site/` ignored (now
  MkDocs output); add `wayback_site/` and `site_src/`.
- **`requirements.txt`:** add `mkdocs-material`, `mkdocs-literate-nav`.
- Work lands on branch `mkdocs-site` (based on `restore-wayback-static`).

## Out of scope (YAGNI)

- Custom domain / DNS.
- Tag/ingredient search beyond built-in full-text search.
- Re-styling beyond Material defaults + Polish strings.
- Regenerating recipes in CI (content is committed).
