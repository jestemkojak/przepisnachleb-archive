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
