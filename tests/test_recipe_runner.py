import json
from pathlib import Path

from recipe_md.runner import Config, source_map, convert_one, run

POST_HTML = """
<html><body>
  <h1>Bagietki</h1>
  <div class="entry_meta">
    <span class="categories"><a href="/category/inne-wypieki/">Inne wypieki</a></span>
    <time datetime="2013-02-20">20 lutego 2013</time>
  </div>
  <div class="entry-content">
    <p>Wymieszać mąkę.</p>
    <a href="../wp-content/uploads/bagietki.jpg">
      <img src="../wp-content/uploads/bagietki-150x150.jpg" alt="Bagietki"/></a>
  </div>
</body></html>
"""


def _make_site(tmp_path):
    site = tmp_path / "site"
    (site / "bagietki").mkdir(parents=True)
    (site / "bagietki" / "index.html").write_text(POST_HTML, encoding="utf-8")
    up = site / "wp-content" / "uploads"
    up.mkdir(parents=True)
    (up / "bagietki.jpg").write_bytes(b"FULLSIZE")          # full-size original
    (up / "bagietki-150x150.jpg").write_bytes(b"THUMB")
    return site


def test_source_map_reads_manifest(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "manifest.json").write_text(json.dumps({
        "http://przepisnachleb.pl/bagietki/": {"status": "ok", "path": "bagietki/index.html"},
    }), encoding="utf-8")
    assert source_map(site)["bagietki/index.html"] == "http://przepisnachleb.pl/bagietki/"


def test_run_converts_post_with_fullsize_image(tmp_path):
    site = _make_site(tmp_path)
    out = tmp_path / "recipes"
    summary = run(Config(site=site, out=out, domain="przepisnachleb.pl"))

    assert summary["converted"] == 1
    md = (out / "bagietki" / "index.md").read_text(encoding="utf-8")
    assert "# Bagietki" in md
    assert "*Inne wypieki*" in md
    assert "![Bagietki](images/bagietki.jpg)" in md           # full-size, rewritten
    # the copied image is the full-size original, not the thumbnail
    assert (out / "bagietki" / "images" / "bagietki.jpg").read_bytes() == b"FULLSIZE"


def test_run_reconstructs_source_without_manifest(tmp_path):
    site = _make_site(tmp_path)
    out = tmp_path / "recipes"
    run(Config(site=site, out=out, domain="przepisnachleb.pl"))
    md = (out / "bagietki" / "index.md").read_text(encoding="utf-8")
    assert "source: https://przepisnachleb.pl/bagietki/" in md


def test_run_skips_non_recipe_pages_at_discovery(tmp_path):
    # Page has .entry_meta but NO .entry-content, so is_single_post filters it
    # before convert_one is called. Therefore converted=0, skipped=0 (not counted).
    site = tmp_path / "site"
    (site / "nieprzepis").mkdir(parents=True)
    (site / "nieprzepis" / "index.html").write_text(
        "<html><body><div class='entry_meta'>"
        "<a href='/category/x/'>X</a></div></body></html>",
        encoding="utf-8",
    )
    out = tmp_path / "recipes"
    summary = run(Config(site=site, out=out, domain="przepisnachleb.pl"))
    assert summary["converted"] == 0
    assert summary["skipped"] == 0
