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
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20200802000000"


def test_prefers_2020_capture_closest_to_anchor():
    caps = [
        _cap("20200115000000"),
        _cap("20200730000000"),
        _cap("20201201000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20200730000000"


def test_falls_back_to_most_recent_older_when_no_2020():
    caps = [
        _cap("20180101000000"),
        _cap("20190615000000"),
        _cap("20211231000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20190615000000"


def test_falls_back_to_earliest_newer_when_only_newer():
    caps = [
        _cap("20211231000000"),
        _cap("20230101000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20211231000000"


def test_groups_by_url():
    caps = [
        _cap("20200801000000", url="http://przepisnachleb.pl/a/"),
        _cap("20200801000000", url="http://przepisnachleb.pl/b/"),
    ]
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    assert set(chosen) == {"http://przepisnachleb.pl/a/", "http://przepisnachleb.pl/b/"}


def test_collapses_url_variants_to_single_best():
    # All of these map to index.html; the 2020-closest one must win.
    caps = [
        _cap("20130406221311", url="http://przepisnachleb.pl"),
        _cap("20210518181234", url="https://przepisnachleb.pl/"),
        _cap("20200808141346", url="http://przepisnachleb.pl:80/"),
    ]
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    # Exactly one capture chosen for the homepage, and it is the 2020 one.
    assert len(chosen) == 1
    only = next(iter(chosen.values()))
    assert only.timestamp == "20200808141346"


def test_malformed_timestamp_does_not_crash_selection():
    caps = [
        _cap("20200230000000"),   # Feb 30 — not a real calendar date
        _cap("20200801000000"),   # valid, the one that should win
    ]
    chosen = select_best(caps, date(2020, 8, 1), "przepisnachleb.pl")
    only = next(iter(chosen.values()))
    assert only.timestamp == "20200801000000"


def test_prefers_anchor_year_not_hardcoded_2020():
    # The preferred year must follow the anchor, not a hardcoded 2020.
    caps = [
        _cap("20200801000000"),   # 2020 — must NOT win when the anchor is 2015
        _cap("20150610000000"),   # anchor-year capture — should win
    ]
    chosen = select_best(caps, date(2015, 6, 1), "przepisnachleb.pl")
    only = next(iter(chosen.values()))
    assert only.timestamp == "20150610000000"
