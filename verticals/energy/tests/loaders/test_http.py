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


class _Status:
    def __init__(self, code):
        self.status_code = code

    def raise_for_status(self):
        if self.status_code >= 400:
            error = http.requests.HTTPError(f"{self.status_code}")
            error.response = self
            raise error


def test_get_with_retry_retries_timeouts_and_server_errors(monkeypatch):
    answers = [http.requests.Timeout("slow"), _Status(502), _Status(200)]

    def fake_get(url, **kw):
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(http.requests, "get", fake_get)
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    assert http.get_with_retry("u").status_code == 200
    assert answers == []


def test_get_with_retry_does_not_retry_client_errors(monkeypatch):
    calls = []
    monkeypatch.setattr(http.requests, "get", lambda url, **kw: calls.append(url) or _Status(404))
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    with pytest.raises(http.requests.HTTPError):
        http.get_with_retry("u")
    assert len(calls) == 1


def test_get_with_retry_gives_up_after_the_last_try(monkeypatch):
    def fake_get(url, **kw):
        raise http.requests.Timeout("slow")

    monkeypatch.setattr(http.requests, "get", fake_get)
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    with pytest.raises(http.requests.Timeout):
        http.get_with_retry("u", retries=3)
