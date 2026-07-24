from __future__ import annotations

import sys
from typing import IO, Any, Dict, Iterable, Optional

import httpx

from httpx_debug import _clipboard
from httpx_debug._curl import is_requests_request, to_curl

_MARKER = "_httpx_debug_hook"


class _Config:
    def __init__(
        self,
        on: str = "error",
        copy: bool = False,
        redact: bool = True,
        redact_headers: Optional[Iterable[str]] = None,
        file: Optional[IO[str]] = None,
        copy_redact: Optional[bool] = None,
    ):
        if on not in ("error", "all"):
            raise ValueError(f'on must be "error" or "all", got {on!r}')
        self.on = on
        self.copy = copy
        self.redact = redact
        self.redact_headers = redact_headers
        self.file = file
        # clipboard redaction follows `redact` unless explicitly overridden;
        # copy_redact=False keeps printed output safe while the clipboard
        # gets a replayable command with real credentials
        self.copy_redact = redact if copy_redact is None else copy_redact


def _emit(request: Any, headline: str, config: _Config) -> None:
    curl = to_curl(request, redact=config.redact, redact_headers=config.redact_headers)
    out = config.file if config.file is not None else sys.stderr
    print(f"# httpx-debug: {headline} ← {request.method} {request.url}", file=out)
    print(curl, file=out)
    if config.copy:
        if config.copy_redact == config.redact:
            clip = curl
        else:
            clip = to_curl(request, redact=config.copy_redact, redact_headers=config.redact_headers)
        _clipboard.copy_text(clip)


def _handle_response(response: httpx.Response, config: _Config) -> None:
    if config.on == "error" and response.status_code < 400:
        return
    _emit(response.request, f"{response.status_code} {response.reason_phrase}", config)


def attach(
    client: Any,
    *,
    on: str = "error",
    copy: bool = False,
    redact: bool = True,
    redact_headers: Optional[Iterable[str]] = None,
    file: Optional[IO[str]] = None,
    copy_redact: Optional[bool] = None,
) -> Any:
    """Install a response hook that prints (and optionally copies) the curl
    command for failing requests. Works on httpx.Client / AsyncClient and on
    requests.Session, including clients handed to third-party SDKs.

    Hooks cannot observe transport exceptions (timeouts, DNS failures); use the
    drop-in httpx_debug.Client / AsyncClient / Session for those.
    """
    config = _Config(
        on=on,
        copy=copy,
        redact=redact,
        redact_headers=redact_headers,
        file=file,
        copy_redact=copy_redact,
    )

    if is_requests_request(client):
        from httpx_debug import _requests

        return _requests.attach(client, config)

    if isinstance(client, httpx.AsyncClient):

        async def hook(response: httpx.Response) -> None:
            _handle_response(response, config)

    else:

        def hook(response: httpx.Response) -> None:  # type: ignore[misc]
            _handle_response(response, config)

    setattr(hook, _MARKER, True)
    hooks = {name: list(fns) for name, fns in client.event_hooks.items()}
    hooks.setdefault("response", []).append(hook)
    client.event_hooks = hooks
    return client


def detach(client: Any) -> None:
    """Remove hooks previously installed by attach()."""
    if is_requests_request(client):
        from httpx_debug import _requests

        _requests.detach(client)
        return
    client.event_hooks = {
        name: [fn for fn in fns if not getattr(fn, _MARKER, False)]
        for name, fns in client.event_hooks.items()
    }


def _pop_debug_kwargs(kwargs: Dict[str, Any]) -> _Config:
    return _Config(
        on=kwargs.pop("debug_on", "error"),
        copy=kwargs.pop("debug_copy", False),
        redact=kwargs.pop("debug_redact", True),
        redact_headers=kwargs.pop("debug_redact_headers", None),
        file=kwargs.pop("debug_file", None),
        copy_redact=kwargs.pop("debug_copy_redact", None),
    )


class Client(httpx.Client):
    """Drop-in httpx.Client that also reports transport errors as curl."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._debug = _pop_debug_kwargs(kwargs)
        super().__init__(*args, **kwargs)

    def send(self, request: httpx.Request, **kwargs: Any) -> httpx.Response:
        try:
            response = super().send(request, **kwargs)
        except httpx.RequestError as exc:
            _emit(request, f"{type(exc).__name__}: {exc}", self._debug)
            raise
        _handle_response(response, self._debug)
        return response


class AsyncClient(httpx.AsyncClient):
    """Drop-in httpx.AsyncClient that also reports transport errors as curl."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._debug = _pop_debug_kwargs(kwargs)
        super().__init__(*args, **kwargs)

    async def send(self, request: httpx.Request, **kwargs: Any) -> httpx.Response:
        try:
            response = await super().send(request, **kwargs)
        except httpx.RequestError as exc:
            _emit(request, f"{type(exc).__name__}: {exc}", self._debug)
            raise
        _handle_response(response, self._debug)
        return response
