from wayback_restore.cdx import Capture, parse_cdx_rows, fetch_cdx, CDX_API


def test_parse_cdx_rows_drops_header():
    rows = [
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
        ["pl,przepisnachleb)/", "20200124020554", "http://przepisnachleb.pl/",
         "text/html", "200", "ABC"],
    ]
    captures = parse_cdx_rows(rows)
    assert captures == [
        Capture("pl,przepisnachleb)/", "20200124020554",
                "http://przepisnachleb.pl/", "text/html", "200", "ABC"),
    ]


def test_parse_cdx_rows_empty():
    assert parse_cdx_rows([]) == []


class _FakeResp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, payload):
        self._payload = payload
        self.last_params = None

    def get(self, url, params=None, timeout=None):
        assert url == CDX_API
        self.last_params = params
        return _FakeResp(self._payload)


def test_fetch_cdx_uses_domain_match_and_parses():
    payload = [
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest"],
        ["pl,przepisnachleb)/", "20200124020554", "http://przepisnachleb.pl/",
         "text/html", "200", "ABC"],
    ]
    session = _FakeSession(payload)
    captures = fetch_cdx("przepisnachleb.pl", session)
    assert session.last_params["matchType"] == "domain"
    assert session.last_params["url"] == "przepisnachleb.pl"
    assert session.last_params["output"] == "json"
    assert session.last_params["fl"] == "urlkey,timestamp,original,mimetype,statuscode,digest"
    assert captures[0].original == "http://przepisnachleb.pl/"
