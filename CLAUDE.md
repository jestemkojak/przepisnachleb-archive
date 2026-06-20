# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A static archive of the defunct Polish baking blog **przepisnachleb.pl**, reconstructed from the Internet Archive and republished as a MkDocs site. The content is produced by a three-stage pipeline; each stage consumes the previous stage's output on disk:

```
wayback-restore  →  wayback_site/   (raw archived HTML + manifest.json)   ← EXTERNAL tool
recipe_md        →  recipes/        (clean per-recipe Markdown + images)  ← committed
site_build       →  site_src/       (MkDocs input)  → mkdocs → site/      (deployed HTML)
```

- **`wayback-restore`** — generic Wayback Machine reconstruction tool. **It does NOT live in this repo**; it is a separate project (<https://github.com/jestemkojak/wayback-restore>), pinned as a dev-only dependency in `requirements-dev.txt`. Nothing here imports it — it is a CLI tool used only to regenerate `wayback_site/`. The stages are coupled by files on disk, not by Python imports.
- **`recipe_md`** — discovers single-post pages in the dump, extracts title/date/categories/body, downloads content photos, and renders RecipeMD-flavored Markdown to `recipes/<slug>/index.md` + `images/`.
- **`site_build`** — reads the committed `recipes/`, copies each recipe into `site_src/` with a Web Archive source footer appended, and generates a Polish home page, per-category index pages, and a `SUMMARY.md` nav (for `mkdocs-literate-nav`). MkDocs Material then builds `site_src/` → `site/`.

**Data directories:** `recipes/` is the committed source of truth for the published site. `wayback_site/`, `site_src/`, and `site/` are all generated build artifacts and are gitignored — regenerate them, don't expect them in a fresh clone.

## Commands

The virtualenv lives at `.venv/`. There is no `pyproject.toml`; runtime deps are in `requirements.txt`, and the content-regeneration tool is pinned in `requirements-dev.txt` (use `uv pip install` — the venv has no `pip` binary). Always invoke tools through the venv:

```bash
uv pip install -r requirements.txt               # setup (Python 3.11+; developed on 3.14)

.venv/bin/python -m pytest                        # full test suite
.venv/bin/python -m pytest tests/test_recipe_render.py -v          # one file
.venv/bin/python -m pytest tests/test_recipe_render.py::test_render_has_frontmatter_title_and_tags -v   # one test

# Build / preview the static site (the common workflow)
.venv/bin/python -m site_build                    # recipes/ → site_src/
.venv/bin/mkdocs serve                            # live preview (run site_build first)
.venv/bin/mkdocs build --strict                   # render site_src/ → site/

# Regenerate content from the archive (rarely needed — recipes/ are committed)
uv pip install -r requirements-dev.txt            # installs the external wayback-restore tool
wayback-restore --domain przepisnachleb.pl --anchor 2018-06-01   # → wayback_site/
.venv/bin/python -m recipe_md --domain przepisnachleb.pl         # wayback_site/ → recipes/
```

`wayback-restore` and `recipe_md` are resumable / network-bound; use `--limit N` for a quick slice before a full multi-thousand-file run.

## Conventions

- **Code style in both in-repo packages (`recipe_md`, `site_build`):** plain module-level functions plus small `@dataclass` records — no classes-with-methods, no framework. Each package has a `runner.py`/`build.py` that orchestrates pure helper modules, and a `__main__.py` exposing a `build_config(argv) -> Config` + `main()` CLI. Match this when adding code.
- **`site_build` uses the Python standard library only** — no third-party imports in the package. (MkDocs and its plugins are invoked as external tools, not imported.)
- **Language split:** the published site is **Polish** (page copy, category names, footers, recipe text); all code, identifiers, comments, and git commit messages are **English**. Polish string literals like category names are data — preserve their diacritics exactly.
- **Tests** use pytest with `tmp_path`, no fixtures/conftest; test files are `tests/test_<package>_<module>.py`.

## Publishing

`.github/workflows/deploy.yml` builds the site (`site_build` → `mkdocs build --strict`) and deploys to GitHub Pages on push to `master`. The build tolerates known broken links in the legacy WordPress content via `validation: links: not_found: ignore` in `mkdocs.yml` — that suppression is deliberate; don't remove it without first cleaning those references out of `recipes/`.
