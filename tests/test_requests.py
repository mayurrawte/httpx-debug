import io

import pytest
import requests
from requests.adapters import HTTPAdapter

import httpx_debug


class _CannedAdapter(HTTPAdapter):
    """A requests transport that returns a canned response or raises — no network."""

    def __init__(self, status=200, exc=None):
        super().__init__()
        self._status = status
        self._exc = exc

    def send(self, request, **kwargs):
        if self._exc is not None:
            raise self._exc
        resp = requests.Response()
        resp.status_code = self._status
        resp.reason = "Canned"
        resp.url = request.url
        resp.request = request
        resp._content = b"{}"
        return resp


def _session(status=200, exc=None, cls=requests.Session, **kwargs):
    s = cls(**kwargs)
    adapter = _CannedAdapter(status, exc)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    return s


def _prepared(method, url, **kwargs):
    return requests.Request(method, url, **kwargs).prepare()


# ---- to_curl on requests.PreparedRequest ----


def test_to_curl_requests_get():
    curl = httpx_debug.to_curl(_prepared("GET", "https://api.example.com/users"))
    assert curl.startswith("curl ")
    assert curl.rstrip().endswith("https://api.example.com/users")
    assert " -X " not in curl


def test_to_curl_requests_post_json_body():
    curl = httpx_debug.to_curl(
        _prepared("POST", "https://api.example.com/u", json={"name": "mayur"})
    )
    assert " -X POST " in curl
    assert '"name": "mayur"' in curl or '"name":"mayur"' in curl


def test_to_curl_requests_redacts_header():
    curl = httpx_debug.to_curl(
        _prepared("GET", "https://api.example.com/", headers={"Authorization": "Bearer sk-secret"})
    )
    assert "sk-secret" not in curl
    assert "Authorization: <redacted>" in curl


def test_to_curl_requests_redacts_url_secrets():
    curl = httpx_debug.to_curl(
        _prepared("GET", "https://user:s3cret@api.example.com/d?api_key=SEK&q=hi")
    )
    assert "s3cret" not in curl
    assert "SEK" not in curl
    assert "q=hi" in curl


def test_to_curl_requests_no_redact_keeps_secrets():
    curl = httpx_debug.to_curl(
        _prepared("GET", "https://api.example.com/?api_key=SEK"),
        redact=False,
    )
    assert "SEK" in curl


# ---- attach(session) via response hooks ----


def test_attach_requests_emits_on_error():
    buf = io.StringIO()
    session = _session(status=500)
    httpx_debug.attach(session, file=buf)
    session.get("http://x.test/boom")
    out = buf.getvalue()
    assert "500" in out
    assert "curl " in out


def test_attach_requests_silent_on_success_when_error_only():
    buf = io.StringIO()
    session = _session(status=200)
    httpx_debug.attach(session, file=buf)
    session.get("http://x.test/ok")
    assert buf.getvalue() == ""


def test_attach_requests_on_all_emits_success():
    buf = io.StringIO()
    session = _session(status=200)
    httpx_debug.attach(session, on="all", file=buf)
    session.get("http://x.test/ok")
    assert "curl " in buf.getvalue()


def test_detach_requests_removes_hook():
    buf = io.StringIO()
    session = _session(status=500)
    httpx_debug.attach(session, file=buf)
    httpx_debug.detach(session)
    session.get("http://x.test/boom")
    assert buf.getvalue() == ""


# ---- drop-in Session (also captures transport errors) ----


def test_session_reports_error_response():
    buf = io.StringIO()
    session = _session(status=503, cls=httpx_debug.Session, debug_file=buf)
    session.get("http://x.test/boom")
    assert "503" in buf.getvalue()


def test_session_captures_connection_error_and_reraises():
    buf = io.StringIO()
    session = _session(
        exc=requests.exceptions.ConnectionError("boom"),
        cls=httpx_debug.Session,
        debug_file=buf,
    )
    with pytest.raises(requests.exceptions.ConnectionError):
        session.get("http://x.test/down")
    assert "ConnectionError" in buf.getvalue()
