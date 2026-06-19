# Restore przepisnachleb.pl from the Wayback Machine — Design

**Date:** 2026-06-19
**Status:** Approved (pending spec review)

## Goal

Produce a **faithful static offline copy** of `przepisnachleb.pl` reconstructed
from the Internet Archive's Wayback Machine, anchored to the **2020** version of
the site. The copy must browse correctly from the local filesystem and remain
suitable for later hosting on any static web server. No WordPress, database, or
PHP — pure static HTML + assets.

## Context / scope

`przepisnachleb.pl` is a defunct WordPress blog (Polish bread recipes), with
content dating back to 2012 and captured through 2020. The Wayback CDX index
shows roughly **2,000 unique URLs** captured during 2020:

- ~665 `text/html` pages (homepage, monthly archives `/YYYY/MM/`, post permalinks)
- ~430 images (jpeg/png/gif)
- 20 CSS files, 36 JS files
- RSS/XML feeds and some WordPress JSON API responses (not required for browsing)
- Most return HTTP 200; only 46 are 404s

Everything needed is available through the **public CDX API** and the **raw
snapshot endpoint**. No rate-limit circumvention or unofficial access is used.

## Non-goals

- Reviving an editable WordPress install or a database.
- Extracting content into structured Markdown/JSON.
- Preserving RSS/JSON API endpoints (downloaded only if referenced as assets).
- Re-crawling the live site (it is dead).

## Snapshot selection rule ("best available, prefer 2020")

For each unique URL the site ever served, exactly one capture is chosen:

1. Pull the **whole domain's** CDX index (all time) in one pass.
2. Keep `200` captures; resolve `301` redirects to their target; drop `404`s.
   `warc/revisit` records are dedup pointers — the Wayback fetch endpoint serves
   the real bytes automatically, so they are treated as valid captures.
3. Group captures by URL. Per-URL selection priority:
   1. The `200` capture **closest to the anchor date** (default `2020-08-01`,
      configurable — chosen because it sits near the heaviest 2020 crawls so most
      URLs have a nearby capture).
   2. If the URL has **no 2020 capture**, the **nearest older** capture.
   3. Only if neither exists, the nearest newer capture.

This is a pure function over the CDX records and is unit-tested.

## Fetching

- Fetch **raw original bytes** via
  `https://web.archive.org/web/{timestamp}id_/{url}`. The `id_` suffix returns
  the file with **no** injected Wayback toolbar or JavaScript.
- Politeness: ~0.5–1.0s delay between requests; exponential backoff and retry on
  `429`/`503`; honor a sane max-retry cap.
- **Resumable**: a JSON manifest records `url → {timestamp, local_path, status}`.
  Re-runs skip already-downloaded files and retry only prior failures.
- Expected runtime: ~30–45 minutes for the full ~2,000 files.

## Output layout

```
site/
  index.html                      ← homepage
  2013/02/index.html              ← monthly archive page
  <post-slug>/index.html          ← each post (pretty permalink)
  wp-content/uploads/.../img.jpg  ← same-domain assets at real paths
  _external/<host>/...            ← off-domain assets (gravatar, CDNs, fonts)
  index@p=1031.html               ← query-string URLs (wget-style @ naming)
```

- Directory-style URLs (`/`, `/2013/02/`, `/slug/`) become `index.html` inside
  the corresponding folder.
- Same-domain assets keep their original path under `site/`.
- Off-domain assets are downloaded under `site/_external/<host>/<path>` so the
  copy is fully offline.
- Query-string URLs are written using wget-style `@key=value` filenames.
- `?p=NNNN` permalinks are predominantly `301` → mapped to their canonical
  permalink target during link rewriting rather than saved separately.

## Link rewriting

- Parse HTML with BeautifulSoup + lxml.
- Rewrite `a@href`, `img@src`, `link@href`, `script@src`, `source@src`, and
  `srcset` entries from absolute `przepisnachleb.pl` URLs (and protocol-relative
  `//host/...` URLs) into **relative** filesystem paths pointing at the local
  copy of each resource.
- Rewrite `url(...)` references inside downloaded CSS files.
- Defensively strip any stray `web.archive.org/web/...` prefixes.
- Resources that were not downloaded are left as their original absolute URL
  (still resolve when the viewer is online).

## Code structure

Small, single-purpose modules, installed into the existing `.venv`:

| Module        | Responsibility                                   | Tested        |
|---------------|--------------------------------------------------|---------------|
| `cdx.py`      | Query the CDX API, return capture records        | mockable      |
| `selector.py` | Choose the best snapshot per URL                 | pure / unit   |
| `paths.py`    | Map a URL to its local filesystem path           | pure / unit   |
| `fetch.py`    | Raw fetch with retry + rate limiting             | mockable      |
| `rewrite.py`  | Rewrite HTML/CSS links to local relative paths   | pure / unit   |
| `__main__.py` | Orchestration, manifest, resume, CLI             | smoke test    |

Dependencies (via `uv`): `requests`, `beautifulsoup4`, `lxml`.

CLI flags: `--anchor` (default `2020-08-01`), `--out` (default `site/`),
`--delay` (default `0.75`s), `--limit` (cap files for a quick test run),
`--external/--no-external` (default: download external assets).

## Testing strategy

- **Unit tests** for the pure logic: snapshot selection, URL→path mapping, and
  link rewriting, using small in-memory CDX/HTML fixtures.
- **Smoke test**: run with `--limit` against a handful of real URLs and confirm
  the resulting pages open and resolve their assets offline.
- Network-touching modules (`cdx`, `fetch`) are exercised via mocked responses.

## Risks / open questions

- **Wayback throttling**: mitigated by delay + backoff; if persistent 429s occur,
  the resumable manifest lets the run be paused and continued later.
- **Imperfect captures**: some referenced assets may simply never have been
  archived; those links remain as original absolute URLs (graceful degradation).
- **Query-string vs permalink duplication**: handled by preferring canonical
  permalinks and mapping `?p=` redirects to them.
