import io

import httpx

import httpx_debug


def sync_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_clipboard_redacted_by_default(monkeypatch):
    copied = {}
    monkeypatch.setattr(
        "httpx_debug._clipboard.copy_text", lambda t: copied.setdefault("text", t) == t
    )
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(500))
    httpx_debug.attach(client, file=buf, copy=True)
    client.get("https://api.example.com/x", headers={"Authorization": "Bearer sk-1"})
    assert "sk-1" not in copied["text"]
    assert "<redacted>" in copied["text"]


def test_copy_redact_false_copies_raw_but_prints_redacted(monkeypatch):
    copied = {}
    monkeypatch.setattr(
        "httpx_debug._clipboard.copy_text", lambda t: copied.setdefault("text", t) == t
    )
    buf = io.StringIO()
    client = sync_client(lambda req: httpx.Response(500))
    httpx_debug.attach(client, file=buf, copy=True, copy_redact=False)
    client.get("https://api.example.com/x", headers={"Authorization": "Bearer sk-1"})
    # clipboard gets the replayable command with the real credential
    assert "Bearer sk-1" in copied["text"]
    # terminal output stays safe to share
    printed = buf.getvalue()
    assert "sk-1" not in printed
    assert "<redacted>" in printed


def test_debug_client_supports_copy_redact(monkeypatch):
    copied = {}
    monkeypatch.setattr(
        "httpx_debug._clipboard.copy_text", lambda t: copied.setdefault("text", t) == t
    )
    buf = io.StringIO()
    client = httpx_debug.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(500)),
        debug_file=buf,
        debug_copy=True,
        debug_copy_redact=False,
    )
    client.get("https://api.example.com/x", headers={"Authorization": "Bearer sk-1"})
    assert "Bearer sk-1" in copied["text"]
    assert "sk-1" not in buf.getvalue()
