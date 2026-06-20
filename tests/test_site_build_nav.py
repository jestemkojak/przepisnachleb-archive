from site_build.catalog import Recipe
from site_build.nav import build_summary


def _r(slug, title, categories):
    return Recipe(slug=slug, title=title, date=None,
                  categories=categories, source="", summary="")


def test_build_summary_nests_recipes_under_category_index():
    groups = {
        "Chleb na zakwasie": [_r("bajgle", "Bajgle", ["Chleb na zakwasie"])],
        "Dodatki": [_r("ajvar", "Ajvar", ["Dodatki"])],
    }
    summary = build_summary(groups)
    lines = summary.splitlines()
    assert lines[0] == "* [Strona główna](index.md)"
    assert "* [Chleb na zakwasie](categories/chleb-na-zakwasie.md)" in lines
    assert "    * [Bajgle](recipes/bajgle/index.md)" in lines
    # category order: zakwasie section appears before Dodatki section
    assert summary.index("chleb-na-zakwasie.md") < summary.index("dodatki.md")


def test_build_summary_lists_multicategory_recipe_under_each():
    r = _r("a", "A", ["Chleb na zakwasie", "Inne wypieki"])
    summary = build_summary({"Chleb na zakwasie": [r], "Inne wypieki": [r]})
    assert summary.count("recipes/a/index.md") == 2
