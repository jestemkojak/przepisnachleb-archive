"""Choose the single best snapshot per URL."""
from collections import defaultdict
from datetime import date

from .paths import url_to_path


def _ts_date(capture):
    t = capture.timestamp
    try:
        return date(int(t[0:4]), int(t[4:6]), int(t[6:8]))
    except (ValueError, IndexError):
        return None


def _anchor_distance(capture, anchor):
    d = _ts_date(capture)
    if d is None:
        return float("inf")
    return abs((d - anchor).days)


def _pick(caps, anchor):
    year = f"{anchor.year:04d}"
    in_year = [c for c in caps if c.timestamp[:4] == year]
    if in_year:
        return min(in_year, key=lambda c: _anchor_distance(c, anchor))
    older = [c for c in caps if c.timestamp[:4] < year]
    if older:
        return max(older, key=lambda c: c.timestamp)
    return min(caps, key=lambda c: c.timestamp)


def select_best(captures, anchor, domain):
    keep = [c for c in captures
            if c.statuscode == "200" or c.mimetype == "warc/revisit"]
    by_path = defaultdict(list)
    for c in keep:
        by_path[url_to_path(c.original, domain)].append(c)
    chosen = {}
    for caps in by_path.values():
        pick = _pick(caps, anchor)
        chosen[pick.original] = pick
    return chosen
