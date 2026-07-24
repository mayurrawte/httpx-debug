from importlib.metadata import PackageNotFoundError, version
from typing import Any

from httpx_debug._clipboard import copy
from httpx_debug._curl import (
    DEFAULT_REDACT_HEADERS,
    DEFAULT_REDACT_PARAMS,
    REDACTED,
    to_curl,
)
from httpx_debug._hooks import AsyncClient, Client, attach, detach

try:
    __version__ = version("httpx-debug")
except PackageNotFoundError:  # running from a source tree without an install
    __version__ = "0.0.0"


def __getattr__(name: str) -> Any:
    # Session lives in _requests, which imports the optional `requests` extra;
    # resolve it lazily so importing httpx_debug never requires requests.
    if name == "Session":
        try:
            from httpx_debug._requests import Session
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "httpx_debug.Session requires the 'requests' extra: "
                "pip install 'httpx-debug[requests]'"
            ) from exc
        return Session
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# NB: Session is intentionally omitted from __all__ so `from httpx_debug import *`
# never triggers the optional requests import. It is still available as
# httpx_debug.Session / `from httpx_debug import Session`.
__all__ = [
    "to_curl",
    "copy",
    "attach",
    "detach",
    "Client",
    "AsyncClient",
    "REDACTED",
    "DEFAULT_REDACT_HEADERS",
    "DEFAULT_REDACT_PARAMS",
    "__version__",
]
