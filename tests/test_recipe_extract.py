from recipe_md.extract import RecipeRecord, extract_record

POST_HTML = """
<html><body>
  <h1>Bagietki</h1>
  <div class="entry_meta">
    Zamieszczony w kategorii:
    <span class="categories"><a href="/category/inne-wypieki/">Inne wypieki</a></span>
    <time datetime="2013-02-20">20 lutego 2013</time>
  </div>
  <div class="entry-content">
    <p>Wymieszać mąkę z wodą.</p>
    <div class="sharedaddy">SHARE THIS</div>
    <script>tracking()</script>
    <p>Piec 20 minut.</p>
  </div>
  <aside id="sidebar_content">
    <section class="widget_taxonomy_list_widget">
      <a href="/tag/drozdze/">drożdże</a>
    </section>
    <time datetime="2018-04-21">21 kwietnia 2018</time>
  </aside>
</body></html>
"""


def test_extract_basic_fields():
    rec = extract_record(POST_HTML, "bagietki", "https://x.test/bagietki/")
    assert rec.slug == "bagietki"
    assert rec.title == "Bagietki"
    assert rec.date == "2013-02-20"               # from .entry_meta, NOT the sidebar time
    assert rec.categories == ["Inne wypieki"]     # category only, not the /tag/ widget
    assert rec.source == "https://x.test/bagietki/"


def test_extract_cleans_fluff_from_content():
    rec = extract_record(POST_HTML, "bagietki", "src")
    assert "Wymieszać mąkę" in rec.content_html
    assert "Piec 20 minut" in rec.content_html
    assert "SHARE THIS" not in rec.content_html    # sharedaddy removed
    assert "tracking" not in rec.content_html       # script removed


def test_extract_returns_none_without_content():
    html = "<html><body><div class='entry_meta'>x</div></body></html>"
    assert extract_record(html, "x", "src") is None
