from site_build.catalog import Recipe, parse_recipe, load_catalog

MD = """---
source: http://przepisnachleb.pl:80/bajgle/
date: 2013-04-04
---

# Bajgle

*Inne wypieki*

Bułki w innym wydaniu – gotowane, a później pieczone.

## Składniki
"""


def test_parse_recipe_reads_frontmatter_title_category_summary():
    r = parse_recipe(MD, "bajgle")
    assert r.slug == "bajgle"
    assert r.title == "Bajgle"
    assert r.date == "2013-04-04"
    assert r.source == "http://przepisnachleb.pl:80/bajgle/"
    assert r.categories == ["Inne wypieki"]
    assert r.summary == "Bułki w innym wydaniu – gotowane, a później pieczone."


def test_parse_recipe_splits_multiple_categories():
    md = MD.replace("*Inne wypieki*", "*Chleb, Chleb na zakwasie*")
    r = parse_recipe(md, "x")
    assert r.categories == ["Chleb", "Chleb na zakwasie"]


def test_parse_recipe_missing_date_is_none():
    md = MD.replace("date: 2013-04-04\n", "")
    r = parse_recipe(md, "x")
    assert r.date is None


def test_load_catalog_reads_tree_sorted(tmp_path):
    for slug in ("zur", "bajgle"):
        d = tmp_path / slug
        d.mkdir()
        (d / "index.md").write_text(MD, encoding="utf-8")
    recipes = load_catalog(tmp_path)
    assert [r.slug for r in recipes] == ["bajgle", "zur"]
    assert all(isinstance(r, Recipe) for r in recipes)
