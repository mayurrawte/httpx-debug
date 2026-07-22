from __future__ import annotations

import shlex
from typing import Any, Iterable, Optional, Tuple

import httpx

REDACTED = "<redacted>"

# angle brackets would be percent-encoded inside a URL, so URL parts use a
# plain-text, URL-safe placeholder instead of REDACTED
_URL_REDACTED = "REDACTED"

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

# query-parameter names whose *values* are treated as secrets (matched
# case-insensitively). Query-string credentials are a common leak vector.
DEFAULT_REDACT_PARAMS = frozenset(
    {
        "api_key",
        "apikey",
        "api-key",
        "key",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "auth",
        "auth_token",
        "authorization",
        "password",
        "passwd",
        "pwd",
        "secret",
        "client_secret",
        "signature",
        "sig",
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

    When ``redact=True`` (the default), sensitive header values, URL userinfo
    passwords, and sensitive query-string values are replaced with a redacted
    placeholder so the command is safe to paste into an issue or chat.
    Streamed bodies are never consumed.

    Note: the request **body is never redacted** — a JSON/form body containing
    e.g. a password or client_secret is shown verbatim. Review before sharing,
    or omit the body.
    """
    sensitive = (
        frozenset(h.lower() for h in redact_headers)
        if redact_headers is not None
        else DEFAULT_REDACT_HEADERS
    )
    body, comment = _body(request)
    tokens = ["curl"]
    # curl defaults to POST when -d is present, so a body-bearing GET needs -X
    if request.method != "GET" or body is not None:
        tokens += ["-X", request.method]
    for name, value in request.headers.multi_items():
        lower = name.lower()
        if lower in _SKIP_HEADERS:
            continue
        if redact and lower in sensitive:
            value = REDACTED
        tokens += ["-H", f"{_display_name(name)}: {value}"]
    if body is not None:
        tokens += ["-d", body]
    tokens.append(_url_str(request.url, redact))
    command = shlex.join(tokens)
    if comment:
        command += "\n" + comment
    return command


def _url_str(url: httpx.URL, redact: bool) -> str:
    """Return the URL as a string, redacting secrets when ``redact`` is set."""
    if not redact:
        return str(url)
    if url.password:
        # copy_with(password=...) drops the username unless it is passed too
        url = url.copy_with(username=url.username or "", password=_URL_REDACTED)
    items = url.params.multi_items()
    if any(name.lower() in DEFAULT_REDACT_PARAMS for name, _ in items):
        redacted: list[tuple[str, Any]] = [
            (name, _URL_REDACTED if name.lower() in DEFAULT_REDACT_PARAMS else value)
            for name, value in items
        ]
        url = url.copy_with(query=str(httpx.QueryParams(redacted)).encode("ascii"))
    return str(url)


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
