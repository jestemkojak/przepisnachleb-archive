from site_build.catalog import Recipe
from site_build.categories import (
    slugify, category_filename, normalize_categories,
    group_by_category, ordered_categories,
)


def _r(slug, title, categories):
    return Recipe(slug=slug, title=title, date=None,
                  categories=categories, source="", summary="")


def test_slugify_handles_polish_diacritics():
    assert slugify("Chleb na drożdżach") == "chleb-na-drozdzach"
    assert slugify("Inne wypieki") == "inne-wypieki"
    assert category_filename("Chleb na zakwasie") == "chleb-na-zakwasie.md"


def test_normalize_drops_umbrella_only_when_specific_present():
    assert normalize_categories(["Chleb", "Chleb na zakwasie"]) == ["Chleb na zakwasie"]
    assert normalize_categories(["Chleb"]) == ["Chleb"]
    assert normalize_categories(["Dodatki"]) == ["Dodatki"]


def test_group_by_category_puts_multicategory_recipe_in_each():
    recipes = [
        _r("a", "A", ["Chleb", "Chleb na zakwasie"]),
        _r("b", "B", ["Inne wypieki"]),
    ]
    groups = group_by_category(recipes)
    assert [r.slug for r in groups["Chleb na zakwasie"]] == ["a"]
    assert [r.slug for r in groups["Inne wypieki"]] == ["b"]
    assert "Chleb" not in groups  # umbrella dropped because specific present


def test_ordered_categories_uses_known_order_then_extras():
    groups = {"Dodatki": [], "Chleb na zakwasie": [], "Zzz": []}
    assert ordered_categories(groups) == ["Chleb na zakwasie", "Dodatki", "Zzz"]
