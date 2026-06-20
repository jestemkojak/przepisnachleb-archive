from pathlib import Path

from site_build.build import Config, build

MD = """---
source: http://x/bajgle/
date: 2013-04-04
---

# Bajgle

*Chleb, Chleb na zakwasie*

Opis przepisu.
"""


def _make_recipes(root):
    d = root / "bajgle"
    (d / "images").mkdir(parents=True)
    (d / "index.md").write_text(MD, encoding="utf-8")
    (d / "images" / "b1.jpg").write_bytes(b"\xff\xd8\xff")


def test_build_generates_tree_with_footer_and_nav(tmp_path):
    recipes = tmp_path / "recipes"
    recipes.mkdir()
    _make_recipes(recipes)
    out = tmp_path / "site_src"

    summary = build(Config(recipes=recipes, out=out))

    assert summary == {"recipes": 1, "categories": 1}
    # recipe copied with image preserved
    assert (out / "recipes" / "bajgle" / "images" / "b1.jpg").is_file()
    # footer appended to the copied recipe page
    page = (out / "recipes" / "bajgle" / "index.md").read_text(encoding="utf-8")
    assert "web.archive.org/web/20130404/" in page
    # home + category page + nav written
    assert (out / "index.md").is_file()
    assert (out / "categories" / "chleb-na-zakwasie.md").is_file()
    assert "recipes/bajgle/index.md" in (out / "SUMMARY.md").read_text(encoding="utf-8")


def test_build_is_idempotent_when_run_twice(tmp_path):
    recipes = tmp_path / "recipes"
    recipes.mkdir()
    _make_recipes(recipes)
    out = tmp_path / "site_src"
    build(Config(recipes=recipes, out=out))
    build(Config(recipes=recipes, out=out))  # must not raise on existing out/
    page = (out / "recipes" / "bajgle" / "index.md").read_text(encoding="utf-8")
    # footer appears exactly once, not duplicated by the second run
    assert page.count("Źródło:") == 1
