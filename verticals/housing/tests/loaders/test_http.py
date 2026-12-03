import pytest

from loaders.sources import http


class _Raw:
    def __init__(self, received):
        self._received = received

    def tell(self):
        return self._received


class _Response:
    """`received` is the bytes that came over the wire; it differs from the body when the response is compressed."""

    def __init__(self, body, headers, received=None):
        self._body, self.headers = body, headers
        self.raw = _Raw(len(body) if received is None else received)

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_download_writes_the_whole_body(monkeypatch, tmp_path):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _Response(b"abcdef", {"Content-Length": "6"}))
    assert http.download("u", tmp_path / "f").read_bytes() == b"abcdef"


def test_download_shorter_than_content_length_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _Response(b"abc", {"Content-Length": "6"}))
    with pytest.raises(IOError, match="got 3 of 6 bytes"):
        http.download("u", tmp_path / "f")


def test_download_of_a_compressed_response_is_checked_against_the_bytes_received(monkeypatch, tmp_path):
    response = _Response(b"abcdefghij", {"Content-Length": "4", "Content-Encoding": "gzip"}, received=4)
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: response)
    assert http.download("u", tmp_path / "f").read_bytes() == b"abcdefghij"


def test_download_without_a_content_length_is_accepted(monkeypatch, tmp_path):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _Response(b"abc", {}))
    assert http.download("u", tmp_path / "f").read_bytes() == b"abc"


def test_browser_headers_carry_a_desktop_user_agent():
    assert http.BROWSER_HEADERS["User-Agent"].startswith("Mozilla/5.0")
    assert "python-requests" not in http.BROWSER_HEADERS["User-Agent"]


class _JsonResponse:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def raise_for_status(self):
        if self.status_code != 200:
            raise http.requests.HTTPError(f"{self.status_code} error")

    def json(self):
        return self._body


def test_get_json_returns_the_parsed_body(monkeypatch):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _JsonResponse(200, {"a": 1}))
    assert http.get_json("u") == {"a": 1}


def test_get_json_raises_on_non_200(monkeypatch):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _JsonResponse(429, {}))
    with pytest.raises(http.requests.HTTPError):
        http.get_json("u")


def test_get_json_pauses_before_the_call(monkeypatch):
    calls = []
    monkeypatch.setattr(http.time, "sleep", lambda s: calls.append(("sleep", s)))
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: calls.append(("get", url)) or _JsonResponse(200, {}))
    http.get_json("u", pause=3)
    assert calls == [("sleep", 3), ("get", "u")]


def test_get_json_sends_the_browser_headers(monkeypatch):
    seen = {}

    def fake(url, **kw):
        seen.update(kw)
        return _JsonResponse(200, {})

    monkeypatch.setattr(http.requests, "get", fake)
    http.get_json("u")
    assert seen["headers"] == http.BROWSER_HEADERS


class _TextResponse:
    def __init__(self, status, text="", headers=None, url="u", history=()):
        self.status_code, self.text, self.headers, self.url, self.history = status, text, headers or {}, url, history

    def raise_for_status(self):
        if self.status_code != 200:
            raise http.requests.HTTPError(f"{self.status_code} error")

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_get_text_returns_the_body_and_sends_the_headers(monkeypatch):
    seen = {}

    def fake(url, **kw):
        seen.update(kw)
        return _TextResponse(200, "a,b")

    monkeypatch.setattr(http.requests, "get", fake)
    assert http.get_text("u", headers={"Accept": "text/csv"}) == "a,b"
    assert seen["headers"]["Accept"] == "text/csv"
    assert seen["headers"]["User-Agent"] == http.BROWSER_HEADERS["User-Agent"]


def test_get_text_raises_on_non_200(monkeypatch):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _TextResponse(404))
    with pytest.raises(http.requests.HTTPError):
        http.get_text("u")


def test_final_url_follows_a_redirect_without_reading_the_body(monkeypatch):
    archive = "https://example.org/archive/2026-11-01/file.zip"
    seen = {}

    def fake(url, **kw):
        seen.update(kw, url=url)
        return _TextResponse(200, url=archive, history=[object()])

    monkeypatch.setattr(http.requests, "get", fake)
    assert http.final_url("https://example.org/latest") == archive
    assert seen["stream"] is True and seen["allow_redirects"] is True


def test_final_url_raises_on_an_error_status(monkeypatch):
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: _TextResponse(500))
    with pytest.raises(http.requests.HTTPError):
        http.final_url("u")


def test_last_modified_returns_the_iso_date(monkeypatch):
    headers = {"Last-Modified": "Wed, 11 Nov 2026 23:30:00 GMT"}
    monkeypatch.setattr(http.requests, "head", lambda url, **kw: _TextResponse(200, headers=headers))
    assert http.last_modified("u") == "2026-11-11"


def test_last_modified_is_none_when_not_sent(monkeypatch):
    monkeypatch.setattr(http.requests, "head", lambda url, **kw: _TextResponse(200))
    assert http.last_modified("u") is None
