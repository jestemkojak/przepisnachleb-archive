"""Orchestrate selection, download, rewriting, and a resumable manifest."""
import json
import os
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


def _save_manifest(path, manifest):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2))
    os.replace(tmp, path)


def run(config, session, manifest_path=None):
    config.out.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_path or (config.out / "manifest.json")

    captures = fetch_cdx(config.domain, session)
    selected = select_best(captures, config.anchor, config.domain)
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
        if not dest.resolve().is_relative_to(config.out.resolve()):
            manifest[url] = {"status": "error", "error": "path escapes output dir"}
            _save_manifest(manifest_path, manifest)
            continue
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
        _save_manifest(manifest_path, manifest)

    return manifest
