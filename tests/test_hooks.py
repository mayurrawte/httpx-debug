import io

import httpx
import pytest

import httpx_debug


def sync_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_attach_prints_redacted_curl_on_error_response():
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(500))
    httpx_debug.attach(client, file=buf)
    client.get("https://api.example.com/x", headers={"Authorization": "Bearer sk-1"})
    out = buf.getvalue()
    assert "httpx-debug: 500" in out
    assert "curl" in out
    assert "<redacted>" in out
    assert "sk-1" not in out


def test_attach_silent_on_success_by_default():
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(200))
    httpx_debug.attach(client, file=buf)
    client.get("https://api.example.com/x")
    assert buf.getvalue() == ""


def test_attach_on_all_prints_for_success():
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(200))
    httpx_debug.attach(client, on="all", file=buf)
    client.get("https://api.example.com/x")
    assert "curl" in buf.getvalue()


def test_attach_preserves_existing_hooks():
    seen = []
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(500))
    client.event_hooks = {"response": [lambda r: seen.append(r.status_code)]}
    httpx_debug.attach(client, file=buf)
    client.get("https://api.example.com/x")
    assert seen == [500]
    assert "curl" in buf.getvalue()


def test_detach_removes_only_our_hook():
    seen = []
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(500))
    client.event_hooks = {"response": [lambda r: seen.append(r.status_code)]}
    httpx_debug.attach(client, file=buf)
    httpx_debug.detach(client)
    client.get("https://api.example.com/x")
    assert buf.getvalue() == ""
    assert seen == [500]


def test_attach_copy_flag_copies_curl(monkeypatch):
    copied = {}
    monkeypatch.setattr(
        "httpx_debug._clipboard.copy_text", lambda t: copied.setdefault("text", t) == t
    )
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(500))
    httpx_debug.attach(client, file=buf, copy=True)
    client.get("https://api.example.com/x")
    assert copied["text"].startswith("curl")


async def test_attach_async_client():
    buf = io.StringIO()
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(503)))
    httpx_debug.attach(client, file=buf)
    async with client:
        await client.get("https://api.example.com/x")
    assert "httpx-debug: 503" in buf.getvalue()


def test_debug_client_emits_on_error_status():
    buf = io.StringIO()
    client = httpx_debug.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(404)), debug_file=buf
    )
    client.get("https://api.example.com/missing")
    assert "httpx-debug: 404" in buf.getvalue()


def test_debug_client_emits_curl_on_connect_error_and_reraises():
    buf = io.StringIO()

    def handler(req):
        raise httpx.ConnectError("connection refused")

    client = httpx_debug.Client(transport=httpx.MockTransport(handler), debug_file=buf)
    with pytest.raises(httpx.ConnectError):
        client.get("https://api.example.com/x")
    out = buf.getvalue()
    assert "ConnectError" in out
    assert "curl" in out


def test_debug_client_silent_on_success():
    buf = io.StringIO()
    client = httpx_debug.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(200)), debug_file=buf
    )
    client.get("https://api.example.com/x")
    assert buf.getvalue() == ""


async def test_debug_async_client_emits_on_timeout_and_reraises():
    buf = io.StringIO()

    def handler(req):
        raise httpx.ReadTimeout("timed out")

    client = httpx_debug.AsyncClient(transport=httpx.MockTransport(handler), debug_file=buf)
    async with client:
        with pytest.raises(httpx.ReadTimeout):
            await client.get("https://api.example.com/slow")
    out = buf.getvalue()
    assert "ReadTimeout" in out
    assert "curl" in out
