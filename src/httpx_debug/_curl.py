from __future__ import annotations

import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Iterable, List, Optional, Tuple, Union, cast

import httpx

if TYPE_CHECKING:
    import requests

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

_Request = Union[httpx.Request, "requests.PreparedRequest"]


@dataclass
class _Parts:
    """A request reduced to the pieces curl needs, independent of the library."""

    method: str
    headers: List[Tuple[str, str]]
    url: Union[httpx.URL, str]
    body: Optional[str]
    comment: Optional[str]


def to_curl(
    request: _Request,
    *,
    redact: bool = True,
    redact_headers: Optional[Iterable[str]] = None,
) -> str:
    """Render an httpx.Request or requests.PreparedRequest as a single-line,
    shell-safe curl command.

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
    if is_requests_request(request):
        parts = _from_requests(request)
    else:
        parts = _from_httpx(cast(httpx.Request, request))
    tokens = ["curl"]
    # curl defaults to POST when -d is present, so a body-bearing GET needs -X
    if parts.method != "GET" or parts.body is not None:
        tokens += ["-X", parts.method]
    for name, value in parts.headers:
        lower = name.lower()
        if lower in _SKIP_HEADERS:
            continue
        if redact and lower in sensitive:
            value = REDACTED
        tokens += ["-H", f"{_display_name(name)}: {value}"]
    if parts.body is not None:
        tokens += ["-d", parts.body]
    tokens.append(_url_str(parts.url, redact))
    command = shlex.join(tokens)
    if parts.comment:
        command += "\n" + parts.comment
    return command


def is_requests_request(obj: Any) -> bool:
    """True if ``obj`` comes from the ``requests`` library — checked without
    importing it, so requests stays an optional dependency."""
    return any(cls.__module__.split(".", 1)[0] == "requests" for cls in type(obj).__mro__)


def _from_httpx(request: httpx.Request) -> _Parts:
    body, comment = _httpx_body(request)
    return _Parts(request.method, list(request.headers.multi_items()), request.url, body, comment)


def _from_requests(prepared: Any) -> _Parts:
    body, comment = _requests_body(getattr(prepared, "body", None))
    headers = [(str(name), str(value)) for name, value in prepared.headers.items()]
    return _Parts(prepared.method or "GET", headers, prepared.url, body, comment)


def _url_str(url: Union[httpx.URL, str], redact: bool) -> str:
    """Return the URL as a string, redacting secrets when ``redact`` is set."""
    if not redact:
        return str(url)
    u = url if isinstance(url, httpx.URL) else httpx.URL(url)
    if u.password:
        # copy_with(password=...) drops the username unless it is passed too
        u = u.copy_with(username=u.username or "", password=_URL_REDACTED)
    items = u.params.multi_items()
    if any(name.lower() in DEFAULT_REDACT_PARAMS for name, _ in items):
        redacted: List[Tuple[str, Any]] = [
            (name, _URL_REDACTED if name.lower() in DEFAULT_REDACT_PARAMS else value)
            for name, value in items
        ]
        u = u.copy_with(query=str(httpx.QueryParams(redacted)).encode("ascii"))
    return str(u)


def _display_name(name: str) -> str:
    # httpx lowercases header names; Title-Case reads closer to what was sent
    return "-".join(part.capitalize() for part in name.split("-")) if name.islower() else name


def _httpx_body(request: httpx.Request) -> Tuple[Optional[str], Optional[str]]:
    try:
        raw = request.content
    except httpx.RequestNotRead:
        return None, "# request body was streamed and is not shown"
    return _decode_body(raw)


def _requests_body(body: Any) -> Tuple[Optional[str], Optional[str]]:
    if body is None:
        return None, None
    if isinstance(body, str):
        return (body, None) if body else (None, None)
    if isinstance(body, bytes):
        return _decode_body(body)
    # a generator / file-like streamed upload — never consume it
    return None, "# request body was streamed and is not shown"


def _decode_body(raw: bytes) -> Tuple[Optional[str], Optional[str]]:
    if not raw:
        return None, None
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, f"# binary request body ({len(raw)} bytes) not shown"
