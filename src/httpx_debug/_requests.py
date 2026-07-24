from __future__ import annotations

from typing import Any, Callable, List

import requests

from httpx_debug._hooks import _MARKER, _Config, _emit, _pop_debug_kwargs

_ResponseHook = Callable[..., Any]


def _handle_response(response: requests.Response, config: _Config) -> None:
    if config.on == "error" and response.status_code < 400:
        return
    headline = f"{response.status_code} {response.reason or ''}".rstrip()
    _emit(response.request, headline, config)


def _make_hook(config: _Config) -> _ResponseHook:
    def hook(response: requests.Response, *args: Any, **kwargs: Any) -> requests.Response:
        _handle_response(response, config)
        return response

    setattr(hook, _MARKER, True)
    return hook


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return list(value) if isinstance(value, list) else [value]


def attach(session: requests.Session, config: _Config) -> requests.Session:
    hooks = _as_list(session.hooks.get("response"))
    hooks.append(_make_hook(config))
    session.hooks["response"] = hooks
    return session


def detach(session: requests.Session) -> None:
    for key, value in list(session.hooks.items()):
        session.hooks[key] = [fn for fn in _as_list(value) if not getattr(fn, _MARKER, False)]


class Session(requests.Session):
    """Drop-in requests.Session that reports failing requests as curl, including
    transport errors (timeouts, connection errors) that response hooks miss.

    Accepts the same debug options as attach(), prefixed: debug_on, debug_copy,
    debug_redact, debug_copy_redact, debug_redact_headers, debug_file.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._debug = _pop_debug_kwargs(kwargs)
        super().__init__(*args, **kwargs)

    def send(self, request: requests.PreparedRequest, **kwargs: Any) -> requests.Response:
        try:
            response = super().send(request, **kwargs)
        except requests.exceptions.RequestException as exc:
            _emit(request, f"{type(exc).__name__}: {exc}", self._debug)
            raise
        _handle_response(response, self._debug)
        return response
