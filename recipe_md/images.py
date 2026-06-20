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
    resolved = posixpath.normpath(posixpath.join(page_rel_dir or ".", parts.path)).lstrip("/")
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
        if anchor is not None and anchor.get("href"):
            href_rel = _to_site_rel(anchor["href"], page_rel_dir, domain)
            if href_rel and href_rel.startswith(_UPLOADS_PREFIX):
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
        if source_rel.startswith("/") or ".." in source_rel.split("/"):
            warnings.append(f"unsafe source path: {source_rel}")
            continue
        src = site_root / source_rel
        if not src.is_file():
            warnings.append(f"missing image: {source_rel}")
            continue
        out_images_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out_images_dir / dest)
    return warnings
