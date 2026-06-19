import pytest

from wayback_restore.fetch import wayback_raw_url, fetch


def test_wayback_raw_url():
    assert wayback_raw_url("20200801000000", "http://przepisnachleb.pl/a/") == \
        "https://web.archive.org/web/20200801000000id_/http://przepisnachleb.pl/a/"


class _Resp:
    def __init__(self, status, content=b""):
        self.status_code = status
        self.content = content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _Session:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = 0

    def get(self, url, timeout=None):
        self.calls += 1
        return self._responses.pop(0)


def test_fetch_retries_then_succeeds():
    session = _Session([_Resp(503), _Resp(503), _Resp(200, b"hello")])
    sleeps = []
    out = fetch("http://x", session, delay=0.1, sleep=sleeps.append)
    assert out == b"hello"
    assert session.calls == 3
    assert sleeps == [0.1, 0.2, 0.1]  # two backoffs, then post-success delay


def test_fetch_raises_on_persistent_error():
    session = _Session([_Resp(503)] * 5)
    with pytest.raises(RuntimeError):
        fetch("http://x", session, delay=0.0, max_retries=5, sleep=lambda _s: None)


def test_fetch_retries_on_429():
    session = _Session([_Resp(429), _Resp(200, b"ok")])
    out = fetch("http://x", session, delay=0.1, sleep=lambda _s: None)
    assert out == b"ok"
    assert session.calls == 2
