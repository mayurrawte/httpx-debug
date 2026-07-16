# httpx-debug — design

**Date:** 2026-07-16
**Status:** approved (validated demand 2026-07-15/16; see README for positioning)

## Problem

Debugging httpx calls today means sprinkling `print(headers) / print(params) / print(url)`
around call sites, then hand-assembling a curl command to reproduce the failure.
Existing packages (curlify, curlify2, curlify3) only do request→curl *conversion* —
no failure triggering, no secret redaction, no clipboard, no async-first design.
httpx's official answer is DEBUG logging, which produces log noise, not a
reproducible command. The OpenAI and Anthropic SDKs are built on httpx, making
"what did my LLM call actually send" a growing instance of this pain.

## Goal (v1)

A tiny, dependency-light package (`httpx` only) that turns any httpx request —
especially a *failing* one — into a paste-able, secret-redacted curl command,
printed and/or copied to the clipboard (working even over SSH via OSC 52).

## Non-goals (v1)

- `requests` support (curlify covers it; may revisit)
- pytest plugin (roadmap v2)
- Other languages (roadmap; concept is portable)
- Response-body capture/pretty-printing (roadmap)

## Public API

```python
import httpx_debug

httpx_debug.to_curl(request, redact=True)          # httpx.Request -> str
httpx_debug.copy(request_or_str, redact=True)      # -> bool (clipboard success)
httpx_debug.attach(client, on="error", copy=False, redact=True, file=None)
httpx_debug.detach(client)
httpx_debug.Client(...) / httpx_debug.AsyncClient(...)  # drop-in subclasses
```

- `to_curl`: single-line curl; skips `Content-Length`/`Host` (curl recomputes);
  redacts sensitive header values by default (`Authorization`, `Cookie`,
  `X-API-Key`, etc.) to `<redacted>`; shell-quotes via `shlex`.
  Body: uses `request.content` when available; streamed bodies emit a
  `# request body was streamed and is not shown` comment; non-UTF-8 bodies emit
  `# binary request body (N bytes) not shown`.
- `attach`: installs httpx event hooks on an existing `Client`/`AsyncClient`
  (sync/async detected automatically). `on="error"` fires on status >= 400;
  `on="all"` fires on every response. Prints to `file` (default stderr);
  `copy=True` also copies to clipboard. Works on clients you don't construct
  yourself (e.g. pass to OpenAI SDK via `http_client=`). Event hooks cannot see
  transport exceptions — documented limitation.
- `Client`/`AsyncClient`: subclasses overriding `send()`, so they additionally
  capture `httpx.RequestError` (timeouts, connection errors), emit the curl,
  and re-raise.
- Clipboard: native tool first (`pbcopy`/`xclip`/`wl-copy`/`clip`), falling back
  to the OSC 52 escape sequence written to `/dev/tty` so copy works over SSH.
  Never raises; returns success bool.

## Architecture

```
src/httpx_debug/
  __init__.py      # public API surface
  _curl.py         # to_curl + redaction
  _clipboard.py    # copy_text: native tools + OSC 52 fallback
  _hooks.py        # attach/detach, Client/AsyncClient subclasses, emit logic
tests/             # pytest; httpx.MockTransport, no network
```

Each module independently testable; `_curl` is pure, `_clipboard` isolated
behind `copy_text(text) -> bool`, `_hooks` composes the two.

## Error handling

Debug tooling must never break the app: hook and clipboard failures are
swallowed (clipboard returns False; emit falls back to print). `to_curl` never
raises on weird bodies — it degrades to explanatory comments.

## Testing

- `_curl`: method/-X rules, header inclusion+skips, redaction on/off + custom
  set, query params, quoting, JSON body, binary body, streamed body.
- `_hooks`: MockTransport 500 → emits; 200 + on="error" → silent; on="all" →
  emits; async variants; Client subclass emits on ConnectError and re-raises;
  detach removes hooks.
- `_clipboard`: monkeypatched subprocess; OSC 52 fallback content.

## Naming / packaging

PyPI name `httpx-debug` (verified unregistered 2026-07-16), import
`httpx_debug`. MIT. `hatchling` build, `requires-python >= 3.9`,
runtime dep: `httpx>=0.23`. Publish with Classic Automation token (per npm/PyPI
CI conventions Mayur uses).

## Roadmap (post-v1)

pytest plugin (curl of last failed request under traceback) · response capture ·
`requests` support · Node sibling package.
