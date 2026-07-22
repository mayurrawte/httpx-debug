from importlib.metadata import PackageNotFoundError, version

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
