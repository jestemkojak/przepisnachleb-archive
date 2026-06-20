"""Map an archived URL to a local filesystem path (site-root relative, posix)."""
import posixpath
from urllib.parse import urlsplit, unquote


def _host(netloc):
    return netloc.split("@")[-1].split(":")[0].lower()


def _is_same_domain(host, site_domain):
    site = site_domain.lower()
    return host == site or host == "www." + site or "www." + host == site


def _has_extension(segment):
    base = segment.lstrip(".")
    return "." in base and not base.endswith(".")


def url_to_path(url, site_domain):
    parts = urlsplit(url)
    host = _host(parts.netloc)
    path = unquote(parts.path)
    path = "/".join(s for s in path.split("/") if s not in ("", ".", ".."))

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
