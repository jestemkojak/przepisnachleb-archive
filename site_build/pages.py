"""Render the home page, category index pages, and recipe source footers."""
from .categories import category_filename, ordered_categories, recipe_sort_key

SITE_TITLE = "Przepis na chleb"
_INTRO = (
    "Archiwum przepisów na chleb i domowe wypieki z bloga "
    "przepisnachleb.pl, odtworzone z Web Archive."
)


def wayback_url(recipe):
    if recipe.date:
        timestamp = recipe.date.replace("-", "")
        return f"https://web.archive.org/web/{timestamp}/{recipe.source}"
    return recipe.source


def source_footer(recipe):
    return (
        "\n\n---\n\n"
        f"*Źródło: [oryginalny przepis (Web Archive)]({wayback_url(recipe)})*\n"
    )


def render_home(groups):
    lines = [f"# {SITE_TITLE}", "", _INTRO, "", "## Kategorie", ""]
    for category in ordered_categories(groups):
        count = len(groups[category])
        lines.append(
            f"- [{category}](categories/{category_filename(category)}) ({count})"
        )
    return "\n".join(lines) + "\n"


def render_category_page(category, recipes):
    ordered = sorted(recipes, key=recipe_sort_key)
    lines = [f"# {category}", "", f"Przepisy w tej kategorii: {len(ordered)}.", ""]
    for recipe in ordered:
        lines.append(f"- [{recipe.title}](../recipes/{recipe.slug}/index.md)")
    return "\n".join(lines) + "\n"
