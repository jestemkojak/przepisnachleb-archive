from pathlib import Path

from recipe_md.images import plan_images, copy_images

D = "przepisnachleb.pl"

# Thumbnail <img> wrapped in an <a> to the full-size; plus a theme image that must be dropped.
CONTENT = """
<p>tekst</p>
<a href="../wp-content/uploads/2013/02/bagietki_1.jpg">
  <img src="../wp-content/uploads/2013/02/bagietki_1-150x150.jpg" alt="Bagietki"/></a>
<img src="../wp-content/themes/striking/images/social/email_16.png" alt="Email"/>
"""


def test_plan_prefers_fullsize_and_drops_theme_image():
    # full-size exists, so it should be chosen; thumbnail and theme image should not appear.
    existing = {"wp-content/uploads/2013/02/bagietki_1.jpg"}
    html, plans = plan_images(CONTENT, "bagietki", D, lambda r: r in existing)
    assert plans == [("wp-content/uploads/2013/02/bagietki_1.jpg", "bagietki_1.jpg")]
    assert 'src="images/bagietki_1.jpg"' in html
    assert "email_16" not in html            # theme image dropped
    assert "150x150" not in html             # thumbnail replaced by full-size
    assert "<a" not in html                  # full-size anchor unwrapped


def test_plan_falls_back_to_displayed_when_fullsize_absent():
    # neither the anchor target nor a stripped original exists -> keep displayed image
    html, plans = plan_images(
        '<img src="../wp-content/uploads/x-150x150.jpg" alt="x"/>',
        "slug", D, lambda r: False,
    )
    assert plans == [("wp-content/uploads/x-150x150.jpg", "x-150x150.jpg")]
    assert 'src="images/x-150x150.jpg"' in html


def test_plan_uses_stripped_original_when_no_anchor():
    existing = {"wp-content/uploads/foo.jpg"}
    html, plans = plan_images(
        '<img src="../wp-content/uploads/foo-300x200.jpg" alt="foo"/>',
        "slug", D, lambda r: r in existing,
    )
    assert plans == [("wp-content/uploads/foo.jpg", "foo.jpg")]
    assert 'src="images/foo.jpg"' in html


def test_copy_images_copies_and_warns(tmp_path):
    site = tmp_path / "site"
    (site / "wp-content" / "uploads").mkdir(parents=True)
    (site / "wp-content" / "uploads" / "a.jpg").write_bytes(b"JPEG")
    out = tmp_path / "recipes" / "slug" / "images"
    warnings = copy_images(
        [("wp-content/uploads/a.jpg", "a.jpg"),
         ("wp-content/uploads/missing.jpg", "missing.jpg")],
        site, out,
    )
    assert (out / "a.jpg").read_bytes() == b"JPEG"
    assert len(warnings) == 1 and "missing.jpg" in warnings[0]


def test_copy_images_rejects_unsafe_source(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    out = tmp_path / "recipes" / "slug" / "images"
    warnings = copy_images(
        [("../../etc/passwd", "passwd"), ("/etc/shadow", "shadow")],
        site, out,
    )
    assert len(warnings) == 2
    assert all("unsafe source path" in w for w in warnings)
    assert not out.exists()  # nothing copied, dir not even created
