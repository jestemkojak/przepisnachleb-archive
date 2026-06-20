from recipe_md.extract import RecipeRecord
from recipe_md.render import to_markdown


def _record(**kw):
    base = dict(slug="bagietki", title="Bagietki", date="2013-02-20",
                categories=["Inne wypieki"], source="https://x.test/bagietki/",
                content_html="<p>Wymieszać mąkę.</p><img src='images/b1.jpg' alt='Bagietki'/>")
    base.update(kw)
    return RecipeRecord(**base)


def test_render_has_frontmatter_title_and_tags():
    md = to_markdown(_record())
    assert md.startswith("---\n")
    assert "source: https://x.test/bagietki/" in md
    assert "date: 2013-02-20" in md
    assert "\n# Bagietki\n" in md
    assert "*Inne wypieki*" in md


def test_render_converts_body_and_keeps_image():
    md = to_markdown(_record())
    assert "Wymieszać mąkę." in md
    assert "![Bagietki](images/b1.jpg)" in md


def test_render_omits_missing_date_and_empty_categories():
    md = to_markdown(_record(date=None, categories=[]))
    assert "date:" not in md
    # no italic tag line when there are no categories
    assert "\n*" not in md
    assert md.endswith("\n")


def test_render_joins_multiple_categories():
    md = to_markdown(_record(categories=["Chleb", "Inne wypieki"]))
    assert "*Chleb, Inne wypieki*" in md
