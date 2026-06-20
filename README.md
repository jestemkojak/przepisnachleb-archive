# przepisnachleb

A static archive of the Polish baking blog **przepisnachleb.pl**, reconstructed
from the Internet Archive and republished as a searchable
[MkDocs](https://www.mkdocs.org/) Material site.

The recipe content (`recipes/`) is committed to this repo and is the single
source of truth for the site. The raw archive dump and the generated site are
build artifacts and are not tracked.

## Pipeline

Content is produced in three stages, each consuming the previous stage's output
on disk:

```
wayback-restore  →  wayback_site/   raw archived HTML + manifest.json   (external tool)
recipe_md        →  recipes/        clean per-recipe Markdown + images  (committed)
site_build       →  site_src/       MkDocs input  → mkdocs → site/      (deployed)
```

- **`wayback-restore`** — generic Wayback Machine reconstruction tool. It lives in
  its own repository: <https://github.com/jestemkojak/wayback-restore>. It is
  needed only to regenerate `wayback_site/` from scratch (see
  [Regenerating content](#regenerating-content)).
- **`recipe_md`** — converts the archived single-post pages into
  `recipes/<slug>/index.md` + `images/`.
- **`site_build`** — turns the committed `recipes/` into MkDocs input
  (`site_src/`): a Polish home page, per-category index pages, and a `SUMMARY.md`
  nav. Standard library only.

## Building the site

```bash
uv pip install -r requirements.txt
python -m site_build          # generate site_src/ from recipes/
mkdocs serve                  # preview at http://127.0.0.1:8000
mkdocs build                  # render static HTML into site/
```

## Deployment

Pushing to `master` runs `.github/workflows/deploy.yml`, which builds the site
and publishes it to GitHub Pages.

**One-time setup:** in the repository's **Settings → Pages**, set the source to
**GitHub Actions**.

## Regenerating content

You only need this to rebuild the recipes from the archive — the committed
`recipes/` already contain the published content. The Wayback tool is a pinned
dev dependency, kept out of `requirements.txt` and the deploy path:

```bash
uv pip install -r requirements-dev.txt        # installs wayback-restore from git
wayback-restore --domain przepisnachleb.pl --anchor 2018-06-01   # → wayback_site/
python -m recipe_md --domain przepisnachleb.pl                   # wayback_site/ → recipes/
```

See the [wayback-restore README](https://github.com/jestemkojak/wayback-restore)
for its full flag reference and how it selects snapshots.

## Tests

```bash
.venv/bin/python -m pytest
```
