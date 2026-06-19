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
