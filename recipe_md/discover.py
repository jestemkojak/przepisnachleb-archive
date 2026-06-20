"""Find convertible recipe-post pages in the downloaded site tree."""
from bs4 import BeautifulSoup

EXCLUDE_SLUGS = {
    "category", "tag", "author", "page", "comments", "feed",
    "wp-content", "wp-includes", "_external",
}


def path_is_candidate(rel_path):
    parts = rel_path.split("/")
    if len(parts) != 2 or parts[1] != "index.html":
        return False
    slug = parts[0]
    if not slug or slug in EXCLUDE_SLUGS or slug.isdigit() or "@" in slug:
        return False
    return True


def is_single_post(html):
    soup = BeautifulSoup(html, "lxml")
    content = soup.select_one(".entry-content")
    return (
        soup.select_one(".entry_meta") is not None
        and content is not None
        and bool(content.get_text(strip=True))
    )


def find_posts(site_root):
    posts = []
    for path in sorted(site_root.glob("*/index.html")):
        rel = f"{path.parent.name}/index.html"
        if not path_is_candidate(rel):
            continue
        html = path.read_text(encoding="utf-8", errors="replace")
        if is_single_post(html):
            posts.append(rel)
    return posts
