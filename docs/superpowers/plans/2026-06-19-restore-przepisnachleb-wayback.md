# Wayback Restore for przepisnachleb.pl — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI tool that reconstructs a faithful static offline copy of `przepisnachleb.pl` from the Wayback Machine, preferring 2020 captures and falling back to the nearest older capture per URL.

**Architecture:** A small package (`wayback_restore`) of focused, single-purpose modules. Pure logic (snapshot selection, URL→path mapping, link rewriting) is separated from I/O (CDX query, raw fetch) so it can be unit-tested without the network. An orchestrating `runner` ties them together with a resumable JSON manifest; `__main__` provides the CLI.

**Tech Stack:** Python 3.14 (existing `.venv`), `requests`, `beautifulsoup4`, `lxml`, `pytest`. Dependencies installed with `uv`.

## Global Constraints

- Target site domain: `przepisnachleb.pl` (default; overridable via `--domain`).
- Default anchor date: `2020-08-01`.
- Snapshot rule: prefer the `200`/`warc/revisit` capture closest to the anchor in 2020; else nearest older capture (pre-2020); else nearest newer.
- Fetch raw bytes only via `https://web.archive.org/web/{timestamp}id_/{url}` (the `id_` modifier — no Wayback toolbar/JS).
- Be polite: default `0.75`s delay between requests, exponential backoff on `429`/`503`. Never circumvent rate limits.
- Runs must be **resumable** via a JSON manifest keyed by normalized URL.
- All filesystem paths inside the output use posix-style separators; URL→path mapping is deterministic.
- Use `uv pip install` (the `.venv` already exists). Tests run with `python -m pytest`.

---

## File Structure

```
wayback_restore/
  __init__.py          # package marker
  cdx.py               # Capture dataclass; query + parse the CDX index
  selector.py          # choose the best snapshot per URL (pure)
  paths.py             # map a URL to its local filesystem path (pure)
  fetch.py             # raw snapshot URL + polite fetch with retry
  rewrite.py           # rewrite HTML/CSS links to local relative paths (pure)
  runner.py            # orchestration: select → download → rewrite → manifest
  __main__.py          # argparse CLI -> runner.run
tests/
  test_cdx.py
  test_selector.py
  test_paths.py
  test_fetch.py
  test_rewrite.py
  test_runner.py
requirements.txt
```

---

## Task 1: Project scaffolding and dependencies

**Files:**
- Create: `requirements.txt`
- Create: `wayback_restore/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/test_smoke.py`

**Interfaces:**
- Consumes: nothing.
- Produces: an importable `wayback_restore` package and a working `pytest` setup.

- [ ] **Step 1: Create `requirements.txt`**

```
requests
beautifulsoup4
lxml
pytest
```

- [ ] **Step 2: Install dependencies into the existing venv with uv**

Run: `uv pip install -r requirements.txt`
Expected: installs `requests`, `beautifulsoup4`, `lxml`, `pytest` (and transitive deps) into `.venv`.

- [ ] **Step 3: Create the package marker**

`wayback_restore/__init__.py`:

```python
"""Reconstruct a static offline copy of a site from the Wayback Machine."""
```

- [ ] **Step 4: Create the tests package marker and a smoke test**

`tests/__init__.py`:

```python
```

`tests/test_smoke.py`:

```python
def test_package_imports():
    import wayback_restore

    assert wayback_restore.__doc__
```

- [ ] **Step 5: Run the smoke test**

Run: `python -m pytest tests/test_smoke.py -v`
Expected: PASS (1 passed).

- [ ] **Step 6: Commit**

```bash
git add requirements.txt wayback_restore/__init__.py tests/__init__.py tests/test_smoke.py
git commit -m "chore: scaffold wayback_restore package and deps"
```

---

## Task 2: CDX index module

**Files:**
- Create: `wayback_restore/cdx.py`
- Test: `tests/test_cdx.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `Capture` — frozen dataclass with fields `urlkey, timestamp, original, mimetype, statuscode, digest` (all `str`).
  - `parse_cdx_rows(rows: list[list[str]]) -> list[Capture]` — drops the header row.
  - `fetch_cdx(domain: str, session) -> list[Capture]` — queries the CDX API for the whole domain (all time) and returns parsed captures.
  - `CDX_API: str` constant.

- [ ] **Step 1: Write the failing test**

`tests/test_cdx.py`:

```python
from wayback_restore.cdx import Capture, parse_cdx_rows, fetch_cdx, CDX_API


def test_parse_cdx_rows_drops_header():
    rows = [
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
        ["pl,przepisnachleb)/", "20200124020554", "http://przepisnachleb.pl/",
         "text/html", "200", "ABC"],
    ]
    captures = parse_cdx_rows(rows)
    assert captures == [
        Capture("pl,przepisnachleb)/", "20200124020554",
                "http://przepisnachleb.pl/", "text/html", "200", "ABC"),
    ]


def test_parse_cdx_rows_empty():
    assert parse_cdx_rows([]) == []


class _FakeResp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, payload):
        self._payload = payload
        self.last_params = None

    def get(self, url, params=None, timeout=None):
        assert url == CDX_API
        self.last_params = params
        return _FakeResp(self._payload)


def test_fetch_cdx_uses_domain_match_and_parses():
    payload = [
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
        ["pl,przepisnachleb)/", "20200124020554", "http://przepisnachleb.pl/",
         "text/html", "200", "ABC"],
    ]
    session = _FakeSession(payload)
    captures = fetch_cdx("przepisnachleb.pl", session)
    assert session.last_params["matchType"] == "domain"
    assert session.last_params["url"] == "przepisnachleb.pl"
    assert captures[0].original == "http://przepisnachleb.pl/"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_cdx.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.cdx'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/cdx.py`:

```python
"""Query and parse the Wayback Machine CDX index."""
from dataclasses import dataclass

CDX_API = "http://web.archive.org/cdx/search/cdx"


@dataclass(frozen=True)
class Capture:
    urlkey: str
    timestamp: str
    original: str
    mimetype: str
    statuscode: str
    digest: str


def parse_cdx_rows(rows):
    """Turn raw CDX JSON rows (header + data) into Capture objects."""
    if not rows:
        return []
    _header, *data = rows
    return [Capture(*row) for row in data]


def fetch_cdx(domain, session):
    """Fetch every capture for `domain` (all time) and parse it."""
    params = {
        "url": domain,
        "matchType": "domain",
        "output": "json",
        "fl": "urlkey,timestamp,original,mimetype,statuscode,digest",
    }
    resp = session.get(CDX_API, params=params, timeout=120)
    resp.raise_for_status()
    return parse_cdx_rows(resp.json())
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_cdx.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add wayback_restore/cdx.py tests/test_cdx.py
git commit -m "feat: add CDX query and parsing"
```

---

## Task 3: Snapshot selector

**Files:**
- Create: `wayback_restore/selector.py`
- Test: `tests/test_selector.py`

**Interfaces:**
- Consumes: `Capture` from `wayback_restore.cdx`.
- Produces:
  - `select_best(captures: list[Capture], anchor: datetime.date) -> dict[str, Capture]` — maps each original URL to its single chosen capture. Keeps only `statuscode == "200"` or `mimetype == "warc/revisit"`; per URL prefers the 2020 capture nearest `anchor`, else the most recent pre-2020 capture, else the earliest remaining.

- [ ] **Step 1: Write the failing test**

`tests/test_selector.py`:

```python
from datetime import date

from wayback_restore.cdx import Capture
from wayback_restore.selector import select_best


def _cap(ts, url="http://przepisnachleb.pl/", status="200", mime="text/html"):
    return Capture("k", ts, url, mime, status, "D" + ts)


def test_drops_non_200_keeps_revisit():
    caps = [
        _cap("20200801000000", status="404"),
        _cap("20200802000000", status="-", mime="warc/revisit"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20200802000000"


def test_prefers_2020_capture_closest_to_anchor():
    caps = [
        _cap("20200115000000"),
        _cap("20200730000000"),
        _cap("20201201000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20200730000000"


def test_falls_back_to_most_recent_older_when_no_2020():
    caps = [
        _cap("20180101000000"),
        _cap("20190615000000"),
        _cap("20211231000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20190615000000"


def test_falls_back_to_earliest_newer_when_only_newer():
    caps = [
        _cap("20211231000000"),
        _cap("20230101000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20211231000000"


def test_groups_by_url():
    caps = [
        _cap("20200801000000", url="http://przepisnachleb.pl/a/"),
        _cap("20200801000000", url="http://przepisnachleb.pl/b/"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert set(chosen) == {"http://przepisnachleb.pl/a/", "http://przepisnachleb.pl/b/"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_selector.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.selector'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/selector.py`:

```python
"""Choose the single best snapshot per URL."""
from collections import defaultdict
from datetime import date


def _ts_date(capture):
    t = capture.timestamp
    return date(int(t[0:4]), int(t[4:6]), int(t[6:8]))


def _pick(caps, anchor):
    in_2020 = [c for c in caps if c.timestamp[:4] == "2020"]
    if in_2020:
        return min(in_2020, key=lambda c: abs((_ts_date(c) - anchor).days))
    older = [c for c in caps if c.timestamp[:4] < "2020"]
    if older:
        return max(older, key=lambda c: c.timestamp)
    return min(caps, key=lambda c: c.timestamp)


def select_best(captures, anchor):
    keep = [c for c in captures
            if c.statuscode == "200" or c.mimetype == "warc/revisit"]
    by_url = defaultdict(list)
    for c in keep:
        by_url[c.original].append(c)
    return {url: _pick(caps, anchor) for url, caps in by_url.items()}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_selector.py -v`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add wayback_restore/selector.py tests/test_selector.py
git commit -m "feat: add per-URL snapshot selection"
```

---

## Task 4: URL → local path mapping

**Files:**
- Create: `wayback_restore/paths.py`
- Test: `tests/test_paths.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `url_to_path(url: str, site_domain: str) -> str` — returns a posix, site-root-relative path. Same-domain (or `www.` variant) URLs keep their real path; other hosts go under `_external/<host>/`. Directory-style URLs get `index.html`; query strings become `@query` filename suffixes (with `/` replaced by `_`).

- [ ] **Step 1: Write the failing test**

`tests/test_paths.py`:

```python
from wayback_restore.paths import url_to_path

D = "przepisnachleb.pl"


def test_homepage():
    assert url_to_path("http://przepisnachleb.pl/", D) == "index.html"


def test_monthly_archive():
    assert url_to_path("http://przepisnachleb.pl/2013/02/", D) == "2013/02/index.html"


def test_pretty_permalink():
    assert url_to_path("http://przepisnachleb.pl/jak-upiec-chleb/", D) == \
        "jak-upiec-chleb/index.html"


def test_asset_keeps_real_path():
    url = "http://przepisnachleb.pl/wp-content/uploads/2013/02/bread.jpg"
    assert url_to_path(url, D) == "wp-content/uploads/2013/02/bread.jpg"


def test_path_without_extension_treated_as_directory():
    assert url_to_path("http://przepisnachleb.pl/o-mnie", D) == "o-mnie/index.html"


def test_query_string_becomes_filename_suffix():
    assert url_to_path("http://przepisnachleb.pl/?p=1031", D) == "index@p=1031.html"


def test_www_is_same_domain():
    assert url_to_path("http://www.przepisnachleb.pl/", D) == "index.html"


def test_external_host_goes_under_external():
    url = "https://secure.gravatar.com/avatar/abc.png"
    assert url_to_path(url, D) == "_external/secure.gravatar.com/avatar/abc.png"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_paths.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.paths'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/paths.py`:

```python
"""Map an archived URL to a local filesystem path (site-root relative, posix)."""
import posixpath
from urllib.parse import urlsplit, unquote


def _host(netloc):
    return netloc.split("@")[-1].split(":")[0].lower()


def _is_same_domain(host, site_domain):
    site = site_domain.lower()
    return host == site or host == "www." + site or "www." + host == site


def _has_extension(segment):
    return "." in segment and not segment.endswith(".")


def url_to_path(url, site_domain):
    parts = urlsplit(url)
    host = _host(parts.netloc)
    path = unquote(parts.path)
    if path.startswith("/"):
        path = path[1:]

    if path == "" or path.endswith("/"):
        path += "index.html"
    else:
        last = path.rsplit("/", 1)[-1]
        if not _has_extension(last):
            path += "/index.html"

    if parts.query:
        safe_query = parts.query.replace("/", "_")
        directory, filename = posixpath.split(path)
        if "." in filename:
            stem, ext = filename.rsplit(".", 1)
            filename = f"{stem}@{safe_query}.{ext}"
        else:
            filename = f"{filename}@{safe_query}"
        path = posixpath.join(directory, filename) if directory else filename

    if _is_same_domain(host, site_domain):
        return path
    return posixpath.join("_external", host, path)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_paths.py -v`
Expected: PASS (8 passed).

- [ ] **Step 5: Commit**

```bash
git add wayback_restore/paths.py tests/test_paths.py
git commit -m "feat: add URL to local path mapping"
```

---

## Task 5: Raw fetch with retry

**Files:**
- Create: `wayback_restore/fetch.py`
- Test: `tests/test_fetch.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `wayback_raw_url(timestamp: str, original: str) -> str` — builds the `…/{timestamp}id_/{original}` URL.
  - `fetch(url: str, session, delay: float = 0.75, max_retries: int = 5, sleep=time.sleep) -> bytes` — GETs the URL, retrying with exponential backoff on `429`/`503`, returns `resp.content`. `sleep` is injectable for tests.

- [ ] **Step 1: Write the failing test**

`tests/test_fetch.py`:

```python
import pytest

from wayback_restore.fetch import wayback_raw_url, fetch


def test_wayback_raw_url():
    assert wayback_raw_url("20200801000000", "http://przepisnachleb.pl/a/") == \
        "https://web.archive.org/web/20200801000000id_/http://przepisnachleb.pl/a/"


class _Resp:
    def __init__(self, status, content=b""):
        self.status_code = status
        self.content = content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _Session:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def get(self, url, timeout=None):
        self.calls += 1
        return self._responses.pop(0)


def test_fetch_retries_then_succeeds():
    session = _Session([_Resp(503), _Resp(503), _Resp(200, b"hello")])
    sleeps = []
    out = fetch("http://x", session, delay=0.1, sleep=sleeps.append)
    assert out == b"hello"
    assert session.calls == 3
    assert sleeps[:2] == [0.1, 0.2]  # exponential backoff between retries


def test_fetch_raises_on_persistent_error():
    session = _Session([_Resp(503)] * 5)
    with pytest.raises(RuntimeError):
        fetch("http://x", session, delay=0.0, max_retries=5, sleep=lambda _s: None)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_fetch.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.fetch'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/fetch.py`:

```python
"""Build raw-snapshot URLs and fetch them politely with retry."""
import time

RETRY_STATUS = {429, 503}


def wayback_raw_url(timestamp, original):
    return f"https://web.archive.org/web/{timestamp}id_/{original}"


def fetch(url, session, delay=0.75, max_retries=5, sleep=time.sleep):
    backoff = delay if delay > 0 else 0.1
    last = None
    for _ in range(max_retries):
        resp = session.get(url, timeout=120)
        last = resp
        if resp.status_code in RETRY_STATUS:
            sleep(backoff)
            backoff *= 2
            continue
        resp.raise_for_status()
        sleep(delay)
        return resp.content
    last.raise_for_status()
    raise RuntimeError(f"exhausted retries for {url}")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_fetch.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add wayback_restore/fetch.py tests/test_fetch.py
git commit -m "feat: add polite raw fetch with retry"
```

---

## Task 6: HTML/CSS link rewriting

**Files:**
- Create: `wayback_restore/rewrite.py`
- Test: `tests/test_rewrite.py`

**Interfaces:**
- Consumes: nothing internal.
- Produces:
  - `normalize_url(url: str) -> str` — canonical key: `http` scheme, lowercased host, strips `:80`, ensures a path (`/`), preserves `?query`, drops fragment. Used as the key type for `url_to_local`.
  - `local_relative(page_path: str, target_path: str) -> str` — posix relative path from the page's directory to the target.
  - `rewrite_html(html: str, page_url: str, page_local_path: str, url_to_local: dict[str, str]) -> str` — rewrites `a/img/link/script/source` `href`/`src` plus `srcset` to local relative paths when the target is in `url_to_local`.
  - `rewrite_css(css: str, css_url: str, css_local_path: str, url_to_local: dict[str, str]) -> str` — rewrites `url(...)` references.
  - `url_to_local` keys are `normalize_url(...)` strings; values are site-root-relative posix paths (as produced by `url_to_path`).

- [ ] **Step 1: Write the failing test**

`tests/test_rewrite.py`:

```python
from wayback_restore.rewrite import (
    normalize_url, local_relative, rewrite_html, rewrite_css,
)


def test_normalize_url_canonicalizes():
    assert normalize_url("http://przepisnachleb.pl:80/A/") == "http://przepisnachleb.pl/A/"
    assert normalize_url("https://przepisnachleb.pl/a/#x") == "http://przepisnachleb.pl/a/"
    assert normalize_url("http://przepisnachleb.pl") == "http://przepisnachleb.pl/"


def test_local_relative_between_pages():
    assert local_relative("a/index.html", "b/index.html") == "../b/index.html"
    assert local_relative("index.html", "wp/x.jpg") == "wp/x.jpg"
    assert local_relative("2013/02/index.html", "wp/x.jpg") == "../../wp/x.jpg"


def _map():
    return {
        "http://przepisnachleb.pl/a/": "a/index.html",
        "http://przepisnachleb.pl/wp/bread.jpg": "wp/bread.jpg",
    }


def test_rewrite_html_anchor_and_img():
    html = (
        '<a href="http://przepisnachleb.pl/a/">link</a>'
        '<img src="http://przepisnachleb.pl/wp/bread.jpg">'
    )
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'href="a/index.html"' in out
    assert 'src="wp/bread.jpg"' in out


def test_rewrite_html_strips_wayback_prefix():
    html = '<img src="https://web.archive.org/web/20200801000000im_/http://przepisnachleb.pl/wp/bread.jpg">'
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'src="wp/bread.jpg"' in out


def test_rewrite_html_leaves_unknown_urls():
    html = '<a href="http://other.example/x">x</a>'
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'href="http://other.example/x"' in out


def test_rewrite_html_preserves_fragment():
    html = '<a href="http://przepisnachleb.pl/a/#section">x</a>'
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'href="a/index.html#section"' in out


def test_rewrite_css_url():
    css = 'body{background:url("http://przepisnachleb.pl/wp/bread.jpg")}'
    out = rewrite_css(css, "http://przepisnachleb.pl/style.css", "style.css", _map())
    assert "url(wp/bread.jpg)" in out
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_rewrite.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.rewrite'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/rewrite.py`:

```python
"""Rewrite archived HTML/CSS links to point at the local static copy."""
import posixpath
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

WAYBACK_RE = re.compile(r"https?://web\.archive\.org/web/\d+[a-z_]*/")
CSS_URL_RE = re.compile(r"""url\(\s*['"]?([^'")]+)['"]?\s*\)""")
_SKIP_PREFIXES = ("data:", "mailto:", "javascript:", "tel:", "#")


def normalize_url(url):
    parts = urlsplit(url)
    host = parts.netloc.split("@")[-1].lower()
    if host.endswith(":80"):
        host = host[:-3]
    path = parts.path or "/"
    query = ("?" + parts.query) if parts.query else ""
    return f"http://{host}{path}{query}"


def local_relative(page_path, target_path):
    base = posixpath.dirname(page_path)
    return posixpath.relpath(target_path, base if base else ".")


def _resolve(value, page_url, page_local_path, url_to_local):
    value = WAYBACK_RE.sub("", value)
    if not value or value.startswith(_SKIP_PREFIXES):
        return None
    absurl = urljoin(page_url, value)
    fragment = ""
    if "#" in absurl:
        absurl, frag = absurl.split("#", 1)
        fragment = "#" + frag
    key = normalize_url(absurl)
    target = url_to_local.get(key)
    if target is None and not key.endswith("/") and "?" not in key:
        target = url_to_local.get(key + "/")
    if target is None:
        return None
    return local_relative(page_local_path, target) + fragment


def _rewrite_srcset(value, page_url, page_local_path, url_to_local):
    out = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        bits = part.split(None, 1)
        rewritten = _resolve(bits[0], page_url, page_local_path, url_to_local)
        url = rewritten if rewritten is not None else bits[0]
        suffix = (" " + bits[1]) if len(bits) > 1 else ""
        out.append(url + suffix)
    return ", ".join(out)


def rewrite_html(html, page_url, page_local_path, url_to_local):
    soup = BeautifulSoup(html, "lxml")
    for tag, attr in (("a", "href"), ("img", "src"), ("link", "href"),
                      ("script", "src"), ("source", "src")):
        for el in soup.find_all(tag):
            if el.has_attr(attr):
                rewritten = _resolve(el[attr], page_url, page_local_path, url_to_local)
                if rewritten is not None:
                    el[attr] = rewritten
    for el in soup.find_all(["img", "source"]):
        if el.has_attr("srcset"):
            el["srcset"] = _rewrite_srcset(
                el["srcset"], page_url, page_local_path, url_to_local)
    return str(soup)


def rewrite_css(css, css_url, css_local_path, url_to_local):
    def repl(match):
        rewritten = _resolve(match.group(1), css_url, css_local_path, url_to_local)
        if rewritten is None:
            return match.group(0)
        return f"url({rewritten})"
    return CSS_URL_RE.sub(repl, css)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_rewrite.py -v`
Expected: PASS (8 passed).

- [ ] **Step 5: Commit**

```bash
git add wayback_restore/rewrite.py tests/test_rewrite.py
git commit -m "feat: add HTML/CSS link rewriting"
```

---

## Task 7: Orchestration runner with resumable manifest

**Files:**
- Create: `wayback_restore/runner.py`
- Test: `tests/test_runner.py`

**Interfaces:**
- Consumes: `fetch_cdx` (`cdx`), `select_best` (`selector`), `url_to_path` (`paths`), `wayback_raw_url`/`fetch` (`fetch`), `normalize_url`/`rewrite_html`/`rewrite_css` (`rewrite`).
- Produces:
  - `Config` dataclass: `domain: str, anchor: date, out: Path, delay: float = 0.75, limit: int | None = None, external: bool = True`.
  - `build_url_map(selected: dict[str, Capture], domain: str) -> dict[str, str]` — `normalize_url(url) -> url_to_path(url, domain)`.
  - `run(config: Config, session, manifest_path: Path | None = None) -> dict` — selects, downloads, rewrites, writes files, and persists the manifest after each item; skips items already marked `"ok"`.

- [ ] **Step 1: Write the failing test**

`tests/test_runner.py`:

```python
import json
from datetime import date
from pathlib import Path

from wayback_restore.cdx import CDX_API
from wayback_restore.runner import Config, build_url_map, run


def test_build_url_map_normalizes_keys():
    from wayback_restore.cdx import Capture
    selected = {"http://przepisnachleb.pl/A/": Capture(
        "k", "20200801000000", "http://przepisnachleb.pl/A/", "text/html", "200", "D")}
    mapping = build_url_map(selected, "przepisnachleb.pl")
    assert mapping == {"http://przepisnachleb.pl/A/": "A/index.html"}


CDX_PAYLOAD = [
    ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
    ["pl,przepisnachleb)/", "20200801000000", "http://przepisnachleb.pl/",
     "text/html", "200", "D1"],
    ["pl,przepisnachleb)/wp/bread.jpg", "20200801000000",
     "http://przepisnachleb.pl/wp/bread.jpg", "image/jpeg", "200", "D2"],
]

HOME_HTML = b'<img src="http://przepisnachleb.pl/wp/bread.jpg">'


class _Resp:
    def __init__(self, *, json_payload=None, content=b"", status=200):
        self._json = json_payload
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        pass

    def json(self):
        return self._json


class _FakeSession:
    def __init__(self):
        self.fetched = []

    def get(self, url, params=None, timeout=None):
        if url == CDX_API:
            return _Resp(json_payload=CDX_PAYLOAD)
        self.fetched.append(url)
        if url.endswith("id_/http://przepisnachleb.pl/"):
            return _Resp(content=HOME_HTML)
        return _Resp(content=b"\xff\xd8JPEGBYTES")


def _config(tmp_path):
    return Config(
        domain="przepisnachleb.pl",
        anchor=date(2020, 8, 1),
        out=tmp_path / "site",
        delay=0.0,
    )


def test_run_downloads_rewrites_and_writes_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    session = _FakeSession()
    manifest = run(_config(tmp_path), session)

    home = (tmp_path / "site" / "index.html").read_text()
    assert 'src="wp/bread.jpg"' in home  # rewritten to local relative path
    assert (tmp_path / "site" / "wp" / "bread.jpg").read_bytes() == b"\xff\xd8JPEGBYTES"
    assert manifest["http://przepisnachleb.pl/"]["status"] == "ok"

    saved = json.loads((tmp_path / "site" / "manifest.json").read_text())
    assert saved["http://przepisnachleb.pl/"]["path"] == "index.html"


def test_run_resumes_and_skips_completed(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    session = _FakeSession()
    run(_config(tmp_path), session)
    first_count = len(session.fetched)

    session2 = _FakeSession()
    run(_config(tmp_path), session2)
    assert session2.fetched == []  # everything already marked ok
    assert first_count == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_runner.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.runner'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/runner.py`:

```python
"""Orchestrate selection, download, rewriting, and a resumable manifest."""
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .cdx import fetch_cdx
from .selector import select_best
from .paths import url_to_path
from .fetch import wayback_raw_url, fetch
from .rewrite import normalize_url, rewrite_html, rewrite_css


@dataclass
class Config:
    domain: str
    anchor: date
    out: Path
    delay: float = 0.75
    limit: int | None = None
    external: bool = True


def build_url_map(selected, domain):
    return {normalize_url(url): url_to_path(url, domain) for url in selected}


def _host(url):
    return url.split("/", 3)[2].split(":")[0].lower()


def _is_same_domain(url, domain):
    host = _host(url)
    return host == domain.lower() or host == "www." + domain.lower()


def _load_manifest(path):
    if path.exists():
        return json.loads(path.read_text())
    return {}


def run(config, session, manifest_path=None):
    config.out.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_path or (config.out / "manifest.json")

    captures = fetch_cdx(config.domain, session)
    selected = select_best(captures, config.anchor)
    if not config.external:
        selected = {u: c for u, c in selected.items()
                    if _is_same_domain(u, config.domain)}

    url_map = build_url_map(selected, config.domain)
    manifest = _load_manifest(manifest_path)

    items = list(selected.items())
    if config.limit is not None:
        items = items[:config.limit]

    for url, capture in items:
        if manifest.get(url, {}).get("status") == "ok":
            continue
        rel = url_map[normalize_url(url)]
        dest = config.out / rel
        try:
            raw = fetch(wayback_raw_url(capture.timestamp, url), session, config.delay)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if capture.mimetype == "text/html":
                text = rewrite_html(raw.decode("utf-8", "replace"), url, rel, url_map)
                dest.write_text(text, encoding="utf-8")
            elif capture.mimetype == "text/css":
                text = rewrite_css(raw.decode("utf-8", "replace"), url, rel, url_map)
                dest.write_text(text, encoding="utf-8")
            else:
                dest.write_bytes(raw)
            manifest[url] = {"status": "ok", "timestamp": capture.timestamp, "path": rel}
        except Exception as exc:  # noqa: BLE001 - record and continue
            manifest[url] = {"status": "error", "error": str(exc)}
        manifest_path.write_text(json.dumps(manifest, indent=2))

    return manifest
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_runner.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add wayback_restore/runner.py tests/test_runner.py
git commit -m "feat: add orchestration runner with resumable manifest"
```

---

## Task 8: CLI entrypoint

**Files:**
- Create: `wayback_restore/__main__.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `Config`, `run` (`runner`).
- Produces:
  - `parse_anchor(s: str) -> date` — parses `YYYY-MM-DD`.
  - `build_config(argv: list[str]) -> Config` — argparse with defaults from Global Constraints; `--external/--no-external`.
  - `main(argv=None)` — builds the config and calls `run` with a real `requests.Session`.

- [ ] **Step 1: Write the failing test**

`tests/test_cli.py`:

```python
from datetime import date
from pathlib import Path

from wayback_restore.__main__ import parse_anchor, build_config


def test_parse_anchor():
    assert parse_anchor("2020-08-01") == date(2020, 8, 1)


def test_build_config_defaults():
    cfg = build_config([])
    assert cfg.domain == "przepisnachleb.pl"
    assert cfg.anchor == date(2020, 8, 1)
    assert cfg.out == Path("site")
    assert cfg.delay == 0.75
    assert cfg.limit is None
    assert cfg.external is True


def test_build_config_overrides():
    cfg = build_config([
        "--domain", "example.com", "--anchor", "2019-01-02",
        "--out", "dump", "--delay", "0.1", "--limit", "5", "--no-external",
    ])
    assert cfg.domain == "example.com"
    assert cfg.anchor == date(2019, 1, 2)
    assert cfg.out == Path("dump")
    assert cfg.delay == 0.1
    assert cfg.limit == 5
    assert cfg.external is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'wayback_restore.__main__'`.

- [ ] **Step 3: Write the implementation**

`wayback_restore/__main__.py`:

```python
"""Command-line entrypoint: python -m wayback_restore [options]."""
import argparse
from datetime import date
from pathlib import Path

import requests

from .runner import Config, run


def parse_anchor(value):
    year, month, day = (int(part) for part in value.split("-"))
    return date(year, month, day)


def build_config(argv):
    parser = argparse.ArgumentParser(prog="wayback_restore")
    parser.add_argument("--domain", default="przepisnachleb.pl")
    parser.add_argument("--anchor", type=parse_anchor, default=date(2020, 8, 1))
    parser.add_argument("--out", type=Path, default=Path("site"))
    parser.add_argument("--delay", type=float, default=0.75)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--external", dest="external", action="store_true", default=True)
    parser.add_argument("--no-external", dest="external", action="store_false")
    args = parser.parse_args(argv)
    return Config(
        domain=args.domain, anchor=args.anchor, out=args.out,
        delay=args.delay, limit=args.limit, external=args.external,
    )


def main(argv=None):
    config = build_config(argv)
    manifest = run(config, requests.Session())
    ok = sum(1 for v in manifest.values() if v.get("status") == "ok")
    errors = sum(1 for v in manifest.values() if v.get("status") == "error")
    print(f"Done: {ok} saved, {errors} errors. Output in {config.out}/")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_cli.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Run the full test suite**

Run: `python -m pytest -v`
Expected: PASS (all tasks' tests green).

- [ ] **Step 6: Live smoke test against a small sample**

Run: `python -m wayback_restore --limit 5 --delay 1.0 --out /tmp/pnch-smoke`
Expected: exits with `Done: N saved, ...`; `/tmp/pnch-smoke/` contains real files and a `manifest.json`. Open `/tmp/pnch-smoke/index.html` in a browser to confirm it renders.

- [ ] **Step 7: Commit**

```bash
git add wayback_restore/__main__.py tests/test_cli.py
git commit -m "feat: add CLI entrypoint"
```

- [ ] **Step 8: Full download (manual, long-running)**

Run: `python -m wayback_restore --out site`
Expected: ~30–45 minutes; resumable if interrupted (re-run the same command). Output static copy in `site/`.

---

## Self-Review Notes

- **Spec coverage:** selection rule → Task 3; raw `id_` fetch + politeness/retry → Task 5; output layout & query/external handling → Task 4; link rewriting (HTML + CSS + srcset + wayback-strip) → Task 6; resumable manifest + external toggle + orchestration → Task 7; CLI flags (`--anchor/--out/--delay/--limit/--external`) → Task 8; testing strategy → unit tests in every task + live smoke (Task 8, Step 6).
- **301 handling refinement:** the spec mentioned resolving `301`s to their targets. In practice the `?p=NNNN` redirect forms duplicate canonical permalinks that are captured independently, so the selector simply drops non-`200`/non-revisit captures; any un-downloaded `?p=` link degrades gracefully to its original absolute URL (consistent with the spec's graceful-degradation risk note).
- **Type consistency:** `Capture` fields and order are fixed in Task 2 and reused unchanged. `url_to_local` keys are always `normalize_url(...)` strings (Tasks 6–7); values are `url_to_path(...)` site-root-relative posix paths (Tasks 4, 7). `fetch(url, session, delay)` signature is consistent between Task 5 and its call in Task 7.
