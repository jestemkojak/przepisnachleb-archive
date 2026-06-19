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
