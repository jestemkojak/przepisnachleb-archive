import json
from datetime import date
from pathlib import Path

from wayback_restore.cdx import CDX_API
from wayback_restore.runner import Config, build_url_map, run


def test_build_url_map_normalizes_keys():
    from wayback_restore.cdx import Capture
    selected = {"http://przepisnachleb.pl/A/": Capture(
        "k", "20200801000000", "http://przepisnachleb.pl/A/", "text/html", "200", "D")}
    mapping = build_url_map(selected, "przepisnachleb.pl")
    assert mapping == {"http://przepisnachleb.pl/A/": "A/index.html"}


CDX_PAYLOAD = [
    ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
    ["pl,przepisnachleb)/", "20200801000000", "http://przepisnachleb.pl/",
     "text/html", "200", "D1"],
    ["pl,przepisnachleb)/wp/bread.jpg", "20200801000000",
     "http://przepisnachleb.pl/wp/bread.jpg", "image/jpeg", "200", "D2"],
]

HOME_HTML = b'<img src="http://przepisnachleb.pl/wp/bread.jpg">'


class _Resp:
    def __init__(self, *, json_payload=None, content=b"", status=200):
        self._json = json_payload
        self.content = content
        self.status_code = status

    def raise_for_status(self):
        pass

    def json(self):
        return self._json


class _FakeSession:
    def __init__(self):
        self.fetched = []

    def get(self, url, params=None, timeout=None):
        if url == CDX_API:
            return _Resp(json_payload=CDX_PAYLOAD)
        self.fetched.append(url)
        if url.endswith("id_/http://przepisnachleb.pl/"):
            return _Resp(content=HOME_HTML)
        return _Resp(content=b"\xff\xd8JPEGBYTES")


def _config(tmp_path):
    return Config(
        domain="przepisnachleb.pl",
        anchor=date(2020, 8, 1),
        out=tmp_path / "site",
        delay=0.0,
    )


def test_run_downloads_rewrites_and_writes_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    session = _FakeSession()
    manifest = run(_config(tmp_path), session)

    home = (tmp_path / "site" / "index.html").read_text()
    assert 'src="wp/bread.jpg"' in home  # rewritten to local relative path
    assert (tmp_path / "site" / "wp" / "bread.jpg").read_bytes() == b"\xff\xd8JPEGBYTES"
    assert manifest["http://przepisnachleb.pl/"]["status"] == "ok"

    saved = json.loads((tmp_path / "site" / "manifest.json").read_text())
    assert saved["http://przepisnachleb.pl/"]["path"] == "index.html"


def test_run_resumes_and_skips_completed(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    session = _FakeSession()
    run(_config(tmp_path), session)
    first_count = len(session.fetched)

    session2 = _FakeSession()
    run(_config(tmp_path), session2)
    assert session2.fetched == []  # everything already marked ok
    assert first_count == 2


CSS_PAYLOAD = [
    ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
    ["pl,przepisnachleb)/style.css", "20200801000000",
     "http://przepisnachleb.pl/style.css", "text/css", "200", "D1"],
    ["pl,przepisnachleb)/wp/bg.jpg", "20200801000000",
     "http://przepisnachleb.pl/wp/bg.jpg", "image/jpeg", "200", "D2"],
]
CSS_BODY = b'body{background:url("http://przepisnachleb.pl/wp/bg.jpg")}'


class _CssSession:
    def get(self, url, params=None, timeout=None):
        if url == CDX_API:
            return _Resp(json_payload=CSS_PAYLOAD)
        if url.endswith("id_/http://przepisnachleb.pl/style.css"):
            return _Resp(content=CSS_BODY)
        return _Resp(content=b"JPEGBYTES")


def test_run_rewrites_css_branch(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    cfg = Config(domain="przepisnachleb.pl", anchor=date(2020, 8, 1),
                 out=tmp_path / "site", delay=0.0)
    run(cfg, _CssSession())
    css = (tmp_path / "site" / "style.css").read_text()
    assert "url(wp/bg.jpg)" in css  # CSS url() rewritten to local relative path


def test_run_records_errors_and_continues(tmp_path, monkeypatch):
    def flaky_fetch(url, session, delay):
        if url.endswith("id_/http://przepisnachleb.pl/wp/bread.jpg"):
            raise RuntimeError("boom")
        return session.get(url).content

    monkeypatch.setattr("wayback_restore.runner.fetch", flaky_fetch)
    session = _FakeSession()
    manifest = run(_config(tmp_path), session)
    assert manifest["http://przepisnachleb.pl/wp/bread.jpg"]["status"] == "error"
    assert manifest["http://przepisnachleb.pl/"]["status"] == "ok"
    saved = json.loads((tmp_path / "site" / "manifest.json").read_text())
    assert saved["http://przepisnachleb.pl/wp/bread.jpg"]["status"] == "error"


# ---------------------------------------------------------------------------
# Fix 1 belt-and-suspenders: dest must stay within config.out
# ---------------------------------------------------------------------------

ESCAPE_PAYLOAD = [
    ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
    # This URL contains a double-slash that historically escaped config.out
    ["pl,przepisnachleb)//etc/passwd", "20200801000000",
     "http://przepisnachleb.pl//etc/passwd", "text/html", "200", "D1"],
    # Normal URL included so run does something
    ["pl,przepisnachleb)/", "20200801000000", "http://przepisnachleb.pl/",
     "text/html", "200", "D2"],
]


class _EscapeSession:
    def get(self, url, params=None, timeout=None):
        if url == CDX_API:
            return _Resp(json_payload=ESCAPE_PAYLOAD)
        return _Resp(content=b"<html></html>")


def test_path_escape_is_blocked_and_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    cfg = Config(domain="przepisnachleb.pl", anchor=date(2020, 8, 1),
                 out=tmp_path / "site", delay=0.0)
    manifest = run(cfg, _EscapeSession())
    # The escaping URL must not have written anything outside the output dir
    assert not (tmp_path / "etc").exists(), "/etc must NOT have been written"
    assert not Path("/etc/passwd/index.html").exists()
    # The normal homepage should still be downloaded
    assert manifest.get("http://przepisnachleb.pl/", {}).get("status") == "ok"


# ---------------------------------------------------------------------------
# Fix 3: manifest file is written atomically (no .tmp left behind on success)
# ---------------------------------------------------------------------------

def test_manifest_write_is_atomic(tmp_path, monkeypatch):
    monkeypatch.setattr("wayback_restore.runner.fetch",
                        lambda url, session, delay: session.get(url).content)
    session = _FakeSession()
    run(_config(tmp_path), session)
    tmp_file = tmp_path / "site" / "manifest.json.tmp"
    assert not tmp_file.exists(), ".tmp sentinel must not remain after successful run"
