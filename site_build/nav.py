"""Generate SUMMARY.md consumed by mkdocs-literate-nav."""
from .categories import category_filename, ordered_categories, recipe_sort_key


def build_summary(groups):
    lines = ["* [Strona główna](index.md)"]
    for category in ordered_categories(groups):
        lines.append(f"* [{category}](categories/{category_filename(category)})")
        for recipe in sorted(groups[category], key=recipe_sort_key):
            lines.append(f"    * [{recipe.title}](recipes/{recipe.slug}/index.md)")
    return "\n".join(lines) + "\n"
