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
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20200802000000"


def test_prefers_2020_capture_closest_to_anchor():
    caps = [
        _cap("20200115000000"),
        _cap("20200730000000"),
        _cap("20201201000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20200730000000"


def test_falls_back_to_most_recent_older_when_no_2020():
    caps = [
        _cap("20180101000000"),
        _cap("20190615000000"),
        _cap("20211231000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20190615000000"


def test_falls_back_to_earliest_newer_when_only_newer():
    caps = [
        _cap("20211231000000"),
        _cap("20230101000000"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert chosen["http://przepisnachleb.pl/"].timestamp == "20211231000000"


def test_groups_by_url():
    caps = [
        _cap("20200801000000", url="http://przepisnachleb.pl/a/"),
        _cap("20200801000000", url="http://przepisnachleb.pl/b/"),
    ]
    chosen = select_best(caps, date(2020, 8, 1))
    assert set(chosen) == {"http://przepisnachleb.pl/a/", "http://przepisnachleb.pl/b/"}
