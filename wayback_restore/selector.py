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
