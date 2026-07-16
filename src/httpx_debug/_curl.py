from __future__ import annotations

import shlex
from typing import Iterable, Optional, Tuple

import httpx

REDACTED = "<redacted>"

DEFAULT_REDACT_HEADERS = frozenset(
    {
        "authorization",
        "proxy-authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "api-key",
        "x-auth-token",
        "x-amz-security-token",
    }
)

# curl derives these itself; including them makes the command wrong when edited
_SKIP_HEADERS = frozenset({"host", "content-length"})


def to_curl(
    request: httpx.Request,
    *,
    redact: bool = True,
    redact_headers: Optional[Iterable[str]] = None,
) -> str:
    """Render an httpx.Request as a single-line, shell-safe curl command.

    Sensitive header values are replaced with ``<redacted>`` unless
    ``redact=False``. Streamed bodies are never consumed.
    """
    sensitive = (
        frozenset(h.lower() for h in redact_headers)
        if redact_headers is not None
        else DEFAULT_REDACT_HEADERS
    )
    tokens = ["curl"]
    if request.method != "GET":
        tokens += ["-X", request.method]
    for name, value in request.headers.multi_items():
        lower = name.lower()
        if lower in _SKIP_HEADERS:
            continue
        if redact and lower in sensitive:
            value = REDACTED
        tokens += ["-H", f"{_display_name(name)}: {value}"]
    body, comment = _body(request)
    if body is not None:
        tokens += ["-d", body]
    tokens.append(str(request.url))
    command = shlex.join(tokens)
    if comment:
        command += "\n" + comment
    return command


def _display_name(name: str) -> str:
    # httpx lowercases header names; Title-Case reads closer to what was sent
    return "-".join(part.capitalize() for part in name.split("-")) if name.islower() else name


def _body(request: httpx.Request) -> Tuple[Optional[str], Optional[str]]:
    try:
        raw = request.content
    except httpx.RequestNotRead:
        return None, "# request body was streamed and is not shown"
    if not raw:
        return None, None
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, f"# binary request body ({len(raw)} bytes) not shown"
