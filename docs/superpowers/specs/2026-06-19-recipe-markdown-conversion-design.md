# Convert Downloaded Site → RecipeMD-flavored Markdown — Design

**Date:** 2026-06-19
**Status:** Draft (pending review)
**Depends on:** the static offline copy produced by `wayback_restore` (the `site/` tree).

## Goal

Convert the recipe posts in the downloaded static site into clean, **one-file-per-recipe
Markdown**, stripping site fluff (nav, sidebar, comments, social, theme chrome) while
**keeping the recipe text and photos**. Output is **RecipeMD-flavored**: it follows
[RecipeMD](https://recipemd.org/specification.html) conventions where they fit (H1 title,
italic comma-separated tags) plus minimal YAML frontmatter for provenance — but it does
**not** fabricate structured ingredient/quantity lists, because the source recipes are
free-form prose with no structured recipe data.

## Context (grounded in the actual download)

Inspection of the downloaded HTML established:

- **No structured recipe data.** Pages carry only generic Yoast SEO `ld+json`
  (`WebSite`, `WebPage`, `Person`, `ImageObject`) — no `@type: Recipe`, no `hrecipe`
  microformat, no recipe-plugin markup. Recipes are prose in the post body.
- **A clean content container exists:** each post has a single `.entry-content`
  element holding exactly the recipe body (no nav/sidebar/comments leak into it).
- **Images are mixed:** a post has ~28 `<img>`, but most are theme chrome (social
  icons, logo, `image_shadow.png`). The real photos live under `wp-content/uploads/...`
  and sit inside `.entry-content`.

These facts make a faithful prose→Markdown extraction the right approach, and rule out
RecipeMD's strict ingredient structure, Cooklang, and JSON-LD extraction (nothing to
extract).

## Non-goals

- Parsing ingredients/quantities/steps out of prose into structured fields.
- Cooklang `.cook` output or schema.org JSON-LD generation.
- Converting listing pages (homepage, monthly archives, category/tag/search, feeds).
- Translating or editing recipe text; conversion is faithful.

## Inputs & outputs

- **Input:** the `site/` directory (default; overridable) and the source domain
  (to resolve same-site image links). The `manifest.json` may be read for the original
  source URL/timestamp of each page.
- **Output:** a `recipes/` directory, one self-contained folder per recipe:

```
recipes/
  <slug>/
    index.md
    images/
      <copied content photos>
```

`<slug>` is the post's URL slug (e.g. `bagietki`).

## Which pages get converted (discovery)

**Recipe posts only.** Static pages (about/contact) are out of scope. A page qualifies
when **all** hold:

1. It is a pretty-permalink page: `site/<slug>/index.html` (one path segment), **not**
   under a date/listing path (`site/index.html`, `site/YYYY/...`, `site/category/`,
   `site/tag/`, `site/author/`, `site/page/`, `site/comments/`, `site/feed/`,
   `site/_external/`), and **not** a query-string file (`*@*.html`).
2. It carries the single-post post-meta block `.entry_meta` (present on the 68 recipe
   posts observed; absent on listing/static pages).
3. It contains a non-empty `.entry-content` element.

Discovery is deterministic and unit-testable against fixture HTML.

## Extraction (one page → record)

From a qualifying page produce a `RecipeRecord`:

- **title** — text of `.entry-title` (fallback: the page `h1`, then `<title>` minus the
  site suffix).
- **slug** — the URL slug from the path.
- **date** — `time[datetime]` attribute if present, else `.entry-date`/`.post-date`
  text parsed to ISO `YYYY-MM-DD`, else `None`.
- **tags** — the post's **category** name(s), scoped to the post meta only:
  `.entry_meta .categories a[href*="/category/"]` (fallback: `.entry_meta a[href*="/category/"]`).
  De-duplicated, order preserved.
  **Do not** scrape page-wide `/tag/` links: on this site those are a global sidebar
  ingredient-cloud widget (`#sidebar_content .widget_taxonomy_list_widget`), byte-identical
  on every post, and carry no per-post meaning. There are no genuine per-post tags; the
  category (e.g. `Inne wypieki`, `Chleb na zakwasie`) is the only real taxonomy.
- **source** — original permalink: looked up from `manifest.json` by local path, else
  reconstructed as `https://<domain>/<slug>/`.
- **content** — the `.entry-content` subtree, **cleaned** (see below), to be rendered.

### Content cleaning (fluff removal inside the body)

Before rendering, remove from the `.entry-content` subtree:

- `script`, `style`, `iframe`, `noscript`, `form`.
- Known noise blocks by class/id substring: `share`, `sharedaddy`, `addtoany`,
  `social`, `related`, `jp-relatedposts`, `post-nav`, `nav`, `author-bio`,
  `print`, `email`, `wp-caption-text` is **kept** (captions are content).
- `<img>` that are **not** content photos (see Images).
- Empty wrapper elements left after the above.

## Images

Within the cleaned `.entry-content`, an `<img>` is a **content photo** iff its resolved
`src` is a same-site file under `wp-content/uploads/` (the real photos). Theme images
(`wp-content/themes/...`), icons, and decorations are dropped.

For each content photo:

1. Resolve its `src` relative to the page's location to a real file inside `site/`.
2. **Use the full-size original.** Thumbnails like `-150x150`/`-628x200` are unusable on
   their own, so resolve to the full-size: if the `<img>` is wrapped in an `<a>` whose
   `href` is a larger `wp-content/uploads/` image, use that target; otherwise strip the
   WordPress dimension suffix (`-WxH`) from the filename and use the original if that file
   was archived, falling back to the displayed image when it was not.
3. Copy the file into `recipes/<slug>/images/<filename>`; on name collisions, suffix a
   counter.
4. Rewrite the Markdown image reference to `images/<filename>`, preserving `alt`.

Images referenced but never archived (missing file in `site/`) are dropped with a
warning recorded in the run summary.

## Rendering (record → RecipeMD-flavored Markdown)

HTML→Markdown via **`markdownify`** (BeautifulSoup-based; converts headings, lists,
bold/italic, links, images; configured to keep `img` and drop stray attributes).

Output shape:

```markdown
---
source: https://<domain>/bagietki/
date: 2013-02-15
---

# Bagietki

*Inne wypieki*

<post body as Markdown, images as ![alt](images/bagietki_1.jpg)>
```

- **YAML frontmatter** carries provenance RecipeMD has no slot for: `source`, `date`.
  Omit keys whose value is unknown.
- **`# Title`** — RecipeMD title (H1).
- **`*Category*`** — RecipeMD tags line (italic, comma-separated), holding the post's
  category name(s); omitted if no category.
- **Body** — the cleaned, converted prose with local image references. No invented
  ingredient/yield structure.

## Code structure

A new package alongside `wayback_restore`, in the same focused-module style:

| Module          | Responsibility                                               | Tested      |
|-----------------|--------------------------------------------------------------|-------------|
| `discover.py`   | Find convertible post pages under `site/`                    | pure / unit |
| `extract.py`    | One page → `RecipeRecord` (title/date/tags/source/content)   | pure / unit |
| `images.py`     | Select content photos, resolve full-size, copy, rewrite refs | unit (tmp)  |
| `render.py`     | `RecipeRecord` → RecipeMD-flavored Markdown string           | pure / unit |
| `runner.py`     | Orchestrate discover → extract → images → render → write     | unit (tmp)  |
| `__main__.py`   | CLI                                                          | unit        |

New dependency (via `uv`): `markdownify` (and `beautifulsoup4`/`lxml`, already present).
YAML frontmatter is emitted by a tiny local writer (no runtime YAML dep needed for the
simple scalar/list values used here).

CLI:

```bash
python -m recipe_md --site site --out recipes --domain <domain> [--posts-only] [--limit N]
```

`--limit` caps the number of recipes for a quick test; `--domain` is required (used to
classify same-site image links and reconstruct source URLs).

## Testing strategy

- **Unit tests** with small HTML fixtures for: discovery classification (post vs page vs
  listing), extraction (title/date/tags/source/content), content cleaning (fluff removed,
  captions kept), image selection (uploads kept, theme/icons dropped) + copy/rewrite into
  `tmp_path`, and render output shape (frontmatter, H1, italic tags, image refs).
- **Smoke test:** run `--limit 5` against the real downloaded `site/` and eyeball the
  resulting `.md` + copied images.

## Resolved decisions

1. **Full-size images:** yes — resolve thumbnails to the full-size original (anchor href,
   else dimension-suffix strip), falling back to the displayed image only if the original
   was not archived.
2. **Scope:** recipe posts only; static pages (about/contact) are excluded.
3. **Taxonomy:** use the post **category** (from `.entry_meta`) as the RecipeMD tag line;
   ignore the page-wide `/tag/` sidebar widget entirely (it is identical site-wide and
   meaningless per post).

## Risks

- **Theme-specific selectors:** `.entry-content`/`.entry-title` are correct for this
  site's theme; the cleaning denylist is best-effort. The smoke test will reveal any
  leakage to tune before a full run.
- **Imperfect dates:** some posts may lack a machine-readable date; frontmatter omits it
  rather than guessing.
