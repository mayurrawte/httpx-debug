import base64
import shutil
import subprocess

import httpx

import httpx_debug
from httpx_debug import _clipboard
from httpx_debug._clipboard import copy_text


class FakeTTY:
    def __init__(self):
        self.data = b""

    def write(self, b):
        self.data += b

    def flush(self):
        pass

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_copy_text_uses_native_tool(monkeypatch):
    calls = {}
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")

    def fake_run(cmd, **kwargs):
        calls["cmd"] = cmd
        calls["input"] = kwargs.get("input")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert copy_text("hello") is True
    assert calls["input"] == b"hello"


def test_copy_text_falls_back_to_osc52_when_no_tool(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    tty = FakeTTY()
    monkeypatch.setattr(_clipboard, "_open_tty", lambda: tty)
    assert copy_text("hi") is True
    assert tty.data.startswith(b"\x1b]52;c;")
    assert base64.b64encode(b"hi") in tty.data


def test_copy_text_never_raises(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda name: None)

    def boom():
        raise OSError("no tty")

    monkeypatch.setattr(_clipboard, "_open_tty", boom)
    assert copy_text("hi") is False


def test_public_copy_converts_request_and_redacts(monkeypatch):
    captured = {}

    def fake_copy_text(text):
        captured["text"] = text
        return True

    monkeypatch.setattr(_clipboard, "copy_text", fake_copy_text)
    req = httpx.Request("GET", "https://api.example.com/", headers={"Authorization": "Bearer sk-1"})
    assert httpx_debug.copy(req) is True
    assert "sk-1" not in captured["text"]
    assert "<redacted>" in captured["text"]


def test_public_copy_accepts_plain_string(monkeypatch):
    captured = {}
    monkeypatch.setattr(_clipboard, "copy_text", lambda t: bool(captured.setdefault("text", t)))
    assert httpx_debug.copy("curl https://x.example") is True
    assert captured["text"] == "curl https://x.example"
