from site_build.catalog import Recipe
from site_build.pages import (
    wayback_url, source_footer, render_home, render_category_page,
)


def _r(slug, title, categories, date=None, source="http://x/p/"):
    return Recipe(slug=slug, title=title, date=date,
                  categories=categories, source=source, summary="")


def test_wayback_url_uses_timestamp_when_date_present():
    r = _r("p", "P", ["Dodatki"], date="2013-04-04", source="http://x/p/")
    assert wayback_url(r) == "https://web.archive.org/web/20130404/http://x/p/"


def test_wayback_url_falls_back_to_plain_source_without_date():
    r = _r("p", "P", ["Dodatki"], date=None, source="http://x/p/")
    assert wayback_url(r) == "http://x/p/"


def test_source_footer_is_polish_and_links_archive():
    r = _r("p", "P", ["Dodatki"], date="2013-04-04")
    footer = source_footer(r)
    assert footer.startswith("\n\n---\n\n")
    assert "Źródło:" in footer
    assert "web.archive.org/web/20130404/" in footer


def test_render_home_lists_categories_in_order_with_counts():
    groups = {
        "Dodatki": [_r("a", "A", ["Dodatki"])],
        "Chleb na zakwasie": [_r("b", "B", ["Chleb na zakwasie"])],
    }
    md = render_home(groups)
    assert md.startswith("# Przepis na chleb\n")
    # known order: zakwasie before Dodatki
    assert md.index("chleb-na-zakwasie.md") < md.index("dodatki.md")
    assert "(1)" in md


def test_render_category_page_sorts_and_links_recipes():
    recipes = [_r("zur", "Żur", ["Dodatki"]), _r("bajgle", "Bajgle", ["Dodatki"])]
    md = render_category_page("Dodatki", recipes)
    assert md.startswith("# Dodatki\n")
    # Bajgle (slug key "bajgle") sorts before Żur (slug key "zur")
    assert md.index("../recipes/bajgle/index.md") < md.index("../recipes/zur/index.md")
