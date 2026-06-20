from pathlib import Path

from recipe_md.discover import path_is_candidate, is_single_post, find_posts


def test_path_is_candidate_accepts_slug_index():
    assert path_is_candidate("bagietki/index.html") is True


def test_path_is_candidate_rejects_listings_and_assets():
    assert path_is_candidate("index.html") is False              # homepage, no slug dir
    assert path_is_candidate("2013/index.html") is False         # numeric (archive year)
    assert path_is_candidate("category/index.html") is False     # excluded slug
    assert path_is_candidate("tag/index.html") is False
    assert path_is_candidate("2013/02/index.html") is False      # two segments
    assert path_is_candidate("index@p=12.html") is False         # query file
    assert path_is_candidate("bagietki/foo.html") is False       # not index.html


POST_HTML = """
<html><body class="single">
  <h1>Bagietki</h1>
  <div class="entry_meta"><span class="categories">
    <a href="/category/inne-wypieki/">Inne wypieki</a></span>
    <time datetime="2013-02-20">20 lutego 2013</time></div>
  <div class="entry-content"><p>Wymieszać mąkę.</p></div>
</body></html>
"""

LISTING_HTML = "<html><body class='archive'><div class='posts'>list</div></body></html>"


def test_is_single_post_true_for_post():
    assert is_single_post(POST_HTML) is True


def test_is_single_post_false_for_listing():
    assert is_single_post(LISTING_HTML) is False


def test_find_posts_filters_tree(tmp_path):
    site = tmp_path / "site"
    (site / "bagietki").mkdir(parents=True)
    (site / "bagietki" / "index.html").write_text(POST_HTML, encoding="utf-8")
    (site / "2013" / "02").mkdir(parents=True)
    (site / "2013" / "02" / "index.html").write_text(LISTING_HTML, encoding="utf-8")
    (site / "category").mkdir()
    (site / "category" / "index.html").write_text(LISTING_HTML, encoding="utf-8")
    (site / "przepisy").mkdir()
    (site / "przepisy" / "index.html").write_text(LISTING_HTML, encoding="utf-8")
    assert find_posts(site) == ["bagietki/index.html"]
