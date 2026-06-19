from datetime import date
from pathlib import Path

from wayback_restore.__main__ import parse_anchor, build_config


def test_parse_anchor():
    assert parse_anchor("2020-08-01") == date(2020, 8, 1)


def test_build_config_defaults():
    cfg = build_config([])
    assert cfg.domain == "przepisnachleb.pl"
    assert cfg.anchor == date(2020, 8, 1)
    assert cfg.out == Path("site")
    assert cfg.delay == 0.75
    assert cfg.limit is None
    assert cfg.external is True


def test_build_config_overrides():
    cfg = build_config([
        "--domain", "example.com", "--anchor", "2019-01-02",
        "--out", "dump", "--delay", "0.1", "--limit", "5", "--no-external",
    ])
    assert cfg.domain == "example.com"
    assert cfg.anchor == date(2019, 1, 2)
    assert cfg.out == Path("dump")
    assert cfg.delay == 0.1
    assert cfg.limit == 5
    assert cfg.external is False
