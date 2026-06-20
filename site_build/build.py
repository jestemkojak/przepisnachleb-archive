"""Generate the MkDocs input tree (site_src/) from committed recipes/."""
import shutil
from dataclasses import dataclass
from pathlib import Path

from .catalog import load_catalog
from .categories import category_filename, group_by_category, ordered_categories
from .nav import build_summary
from .pages import render_category_page, render_home, source_footer


@dataclass
class Config:
    recipes: Path = Path("recipes")
    out: Path = Path("site_src")


def build(config):
    recipes = load_catalog(config.recipes)
    if config.out.exists():
        shutil.rmtree(config.out)
    (config.out / "categories").mkdir(parents=True)
    for recipe in recipes:
        dest = config.out / "recipes" / recipe.slug
        shutil.copytree(config.recipes / recipe.slug, dest)
        with (dest / "index.md").open("a", encoding="utf-8") as fh:
            fh.write(source_footer(recipe))
    groups = group_by_category(recipes)
    for category in ordered_categories(groups):
        page = render_category_page(category, groups[category])
        (config.out / "categories" / category_filename(category)).write_text(
            page, encoding="utf-8"
        )
    (config.out / "index.md").write_text(render_home(groups), encoding="utf-8")
    (config.out / "SUMMARY.md").write_text(build_summary(groups), encoding="utf-8")
    return {"recipes": len(recipes), "categories": len(groups)}
