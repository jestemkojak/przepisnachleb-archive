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
