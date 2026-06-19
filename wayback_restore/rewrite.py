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
