from pathlib import Path

import pytest

from recipe_md.__main__ import build_config


def test_build_config_defaults():
    cfg = build_config(["--domain", "example.com"])
    assert cfg.site == Path("wayback_site")
    assert cfg.out == Path("recipes")
    assert cfg.domain == "example.com"
    assert cfg.limit is None


def test_build_config_overrides():
    cfg = build_config(["--domain", "x.com", "--site", "dump",
                        "--out", "md", "--limit", "5"])
    assert cfg.site == Path("dump")
    assert cfg.out == Path("md")
    assert cfg.limit == 5


def test_domain_is_required():
    with pytest.raises(SystemExit):
        build_config([])
