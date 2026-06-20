"""Recipe category taxonomy: order, umbrella rule, slugs, and grouping."""
from collections import defaultdict

CATEGORY_ORDER = [
    "Chleb na zakwasie",
    "Chleb na drożdżach",
    "Inne wypieki",
    "Dodatki",
]
UMBRELLA = "Chleb"

_PL_MAP = str.maketrans({
    "ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n",
    "ó": "o", "ś": "s", "ź": "z", "ż": "z",
})


def slugify(text):
    base = text.lower().translate(_PL_MAP)
    slug = "".join(ch if ch.isalnum() else "-" for ch in base)
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug.strip("-")


def category_filename(category):
    return f"{slugify(category)}.md"


def normalize_categories(categories):
    cats = list(categories)
    if UMBRELLA in cats and len(cats) > 1:
        cats = [c for c in cats if c != UMBRELLA]
    return cats


def recipe_sort_key(recipe):
    return slugify(recipe.title)


def group_by_category(recipes):
    groups = defaultdict(list)
    for recipe in recipes:
        for category in normalize_categories(recipe.categories):
            groups[category].append(recipe)
    return dict(groups)


def ordered_categories(groups):
    known = [c for c in CATEGORY_ORDER if c in groups]
    extra = sorted((c for c in groups if c not in CATEGORY_ORDER), key=slugify)
    return known + extra
