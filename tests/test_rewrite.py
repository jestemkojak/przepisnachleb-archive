from wayback_restore.rewrite import (
    normalize_url, local_relative, rewrite_html, rewrite_css,
)


def test_normalize_url_canonicalizes():
    assert normalize_url("http://przepisnachleb.pl:80/A/") == "http://przepisnachleb.pl/A/"
    assert normalize_url("https://przepisnachleb.pl/a/#x") == "http://przepisnachleb.pl/a/"
    assert normalize_url("http://przepisnachleb.pl") == "http://przepisnachleb.pl/"


def test_local_relative_between_pages():
    assert local_relative("a/index.html", "b/index.html") == "../b/index.html"
    assert local_relative("index.html", "wp/x.jpg") == "wp/x.jpg"
    assert local_relative("2013/02/index.html", "wp/x.jpg") == "../../wp/x.jpg"


def _map():
    return {
        "http://przepisnachleb.pl/a/": "a/index.html",
        "http://przepisnachleb.pl/wp/bread.jpg": "wp/bread.jpg",
    }


def test_rewrite_html_anchor_and_img():
    html = (
        '<a href="http://przepisnachleb.pl/a/">link</a>'
        '<img src="http://przepisnachleb.pl/wp/bread.jpg">'
    )
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'href="a/index.html"' in out
    assert 'src="wp/bread.jpg"' in out


def test_rewrite_html_strips_wayback_prefix():
    html = '<img src="https://web.archive.org/web/20200801000000im_/http://przepisnachleb.pl/wp/bread.jpg">'
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'src="wp/bread.jpg"' in out


def test_rewrite_html_leaves_unknown_urls():
    html = '<a href="http://other.example/x">x</a>'
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'href="http://other.example/x"' in out


def test_rewrite_html_preserves_fragment():
    html = '<a href="http://przepisnachleb.pl/a/#section">x</a>'
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    assert 'href="a/index.html#section"' in out


def test_rewrite_html_srcset_preserves_descriptors():
    html = (
        '<img srcset="http://przepisnachleb.pl/wp/bread.jpg 800w, '
        'http://other.example/x.jpg 1600w">'
    )
    out = rewrite_html(html, "http://przepisnachleb.pl/", "index.html", _map())
    # known URL rewritten to local path, descriptor kept
    assert "wp/bread.jpg 800w" in out
    # unknown URL left untouched, descriptor kept
    assert "http://other.example/x.jpg 1600w" in out


def test_rewrite_css_url():
    css = 'body{background:url("http://przepisnachleb.pl/wp/bread.jpg")}'
    out = rewrite_css(css, "http://przepisnachleb.pl/style.css", "style.css", _map())
    assert "url(wp/bread.jpg)" in out
