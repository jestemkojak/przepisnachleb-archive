# wayback_restore

Reconstruct a faithful **static offline copy** of a website from the
[Internet Archive Wayback Machine](https://web.archive.org/).

Given a domain and a target date, it finds the best archived snapshot of every
page and asset the site ever served, downloads the **raw** original bytes (no
Wayback toolbar or injected scripts), and rewrites internal links so the result
browses correctly from your local filesystem — and can later be hosted on any
static web server. No database, no PHP, just files.

## Features

- **Whole-site reconstruction** from the public CDX index — pages, images, CSS,
  JS, and other assets.
- **Smart snapshot selection:** for each resource, picks the capture closest to
  your target date, with sensible fallbacks (see [How it works](#how-it-works)).
- **Raw captures** via the Wayback `id_` endpoint — the original file, unmodified.
- **Offline link rewriting:** `<a>`, `<img>`, `<link>`, `<script>`, `<source>`,
  `srcset`, and CSS `url(...)` references are rewritten to local relative paths.
- **External assets** (other hosts referenced by the site) are downloaded under
  `_external/<host>/` so the copy is fully self-contained.
- **Resumable:** progress is tracked in a JSON manifest; re-running skips work
  already done and retries only what failed.
- **Polite by design:** a configurable delay between requests and exponential
  backoff on rate-limit responses. It does not attempt to circumvent any
  archive limits.

## Requirements

- Python 3.11+ (developed against 3.14)
- [`uv`](https://github.com/astral-sh/uv) (or plain `pip`)

## Install

```bash
uv venv
uv pip install -r requirements.txt
```

(Or with stock tooling: `python -m venv .venv && .venv/bin/pip install -r requirements.txt`.)

## Usage

```bash
python -m wayback_restore --domain example.com --anchor 2018-06-01 --out example-site
```

Open `example-site/index.html` in a browser to view the restored site.

### Options

| Flag                       | Default      | Description                                                        |
|----------------------------|--------------|--------------------------------------------------------------------|
| `--domain`                 | *(required)* | The site to restore, e.g. `example.com`.                           |
| `--anchor`                 | `2020-08-01` | Target date (`YYYY-MM-DD`). Snapshots nearest this date are preferred. |
| `--out`                    | `wayback_site` | Output directory.                                                  |
| `--delay`                  | `0.75`       | Seconds to wait between requests (politeness).                     |
| `--limit`                  | *(none)*     | Cap the number of resources downloaded — handy for a quick test.  |
| `--external` / `--no-external` | `--external` | Download (or skip) assets hosted on other domains.            |

### A quick test run first

Before a full multi-thousand-file download, try a small slice:

```bash
python -m wayback_restore --domain example.com --anchor 2018-06-01 --limit 10 --out /tmp/test
```

### Resuming

If a run is interrupted, just run the **same command again**. The manifest at
`<out>/manifest.json` records every resource's status; completed items are
skipped and only the remainder (and prior failures) are fetched.

## How it works

1. **Index.** Queries the Wayback CDX API for every capture of the domain
   (all time).
2. **Select.** Keeps successful captures (`200` plus dedup `revisit` records),
   groups them by the local file they map to, and picks **one** per file:
   - the capture from the **anchor's year** closest to the anchor date;
   - otherwise the most recent capture from **before** that year;
   - otherwise the earliest remaining capture.

   Grouping by output path means URL variants that resolve to the same file
   (`http`/`https`, `:80`, trailing-slash and `?`-only forms) collapse to a
   single best snapshot instead of overwriting each other.
3. **Fetch.** Downloads raw bytes from
   `https://web.archive.org/web/{timestamp}id_/{url}` — the `id_` modifier
   returns the original file with no archive wrapper.
4. **Write & rewrite.** Saves each file mirroring the URL structure; HTML and
   CSS have their links rewritten to local relative paths.
5. **Record.** Persists the manifest after every item (atomically) for
   resumability.

### Output layout

```
<out>/
  index.html                      # homepage
  2013/02/index.html              # a dated archive / section page
  some-page/index.html            # a pretty-permalink page
  assets/css/style.css            # same-domain assets at their real paths
  _external/<host>/...            # assets from other domains
  index@q=value.html              # query-string URLs (wget-style @ naming)
  manifest.json                   # progress / resume state
```

## Limitations

- **Redirects (`301`) are not followed.** A resource whose only capture is a
  redirect is skipped; links to it degrade gracefully to their original absolute
  URL (which still resolves when you are online). In practice these are usually
  duplicate forms of a canonical page that *is* captured.
- **Only what was archived.** If the Wayback Machine never captured a particular
  asset, it cannot be restored; the corresponding link is left as its original
  absolute URL.
- **Best-effort fidelity.** Dynamic behavior that depended on a live server
  (search, comments, forms) won't function in a static copy.

## Development

The code is organized into small, single-purpose modules:

| Module        | Responsibility                                      |
|---------------|-----------------------------------------------------|
| `cdx.py`      | Query and parse the CDX index                       |
| `selector.py` | Choose the best snapshot per output path            |
| `paths.py`    | Map a URL to a safe local filesystem path           |
| `fetch.py`    | Raw snapshot fetch with retry/backoff               |
| `rewrite.py`  | Rewrite HTML/CSS links to local relative paths      |
| `runner.py`   | Orchestration, manifest, resume                     |
| `__main__.py` | Command-line interface                              |

Run the test suite:

```bash
.venv/bin/python -m pytest
```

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
