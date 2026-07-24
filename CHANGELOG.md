# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0]

### Added
- **`requests` support** (optional extra: `pip install 'httpx-debug[requests]'`). `to_curl`, `copy`, `attach`/`detach` auto-detect and accept `requests` objects, and a drop-in `httpx_debug.Session` also captures transport errors (timeouts, connection errors). Same redaction and options as the httpx side.

### Changed
- `to_curl` / `attach` / `detach` are now polymorphic across httpx and requests; the curl-rendering + redaction core was extracted to a library-neutral module. httpx behavior is unchanged.

## [0.1.1]

### Security
- Redaction now covers **URL userinfo passwords** (`https://user:••••@host`) and **sensitive query-string values** (`?api_key=…`, `?token=…`, etc.), not just headers. Previously these were printed and copied verbatim even with `redact=True`.

### Added
- `httpx_debug.__version__`, resolved from installed package metadata.
- `DEFAULT_REDACT_PARAMS` — the set of query-parameter names whose values are redacted.
- `py.typed` marker so downstream type checkers pick up the library's type hints (PEP 561).
- Richer PyPI metadata: per-version Python classifiers, `Typing :: Typed`, and Repository/Issues/Changelog project URLs.

### Changed
- A GET request that carries a body now emits an explicit `-X GET` (curl otherwise treats `-d` as POST).
- `release.yml` split into a test gate → publish job, scoping `id-token: write` to the publish step.
- CI cache keyed on `pyproject.toml` (the lockfile is not committed), removing the `setup-uv` cache warning.

### Notes
- Request **bodies are still not redacted** — this is documented in the README as a known limitation.

## [0.1.0]

### Added
- `to_curl(request)` — turn an `httpx.Request` into a single-line, secret-redacted curl command.
- `copy(request_or_str)` — copy the curl command to the clipboard (native tools, with an OSC 52 fallback that works over SSH).
- `attach(client, ...)` / `detach(client)` — install failure-aware event hooks on any `httpx.Client`/`AsyncClient`, including SDK-provided clients (OpenAI, Anthropic) via `http_client=`.
- Drop-in `Client` / `AsyncClient` subclasses that additionally capture transport errors (timeouts, connection errors).
- `copy_redact` option — print a redacted command while copying a replayable one to the clipboard.

[Unreleased]: https://github.com/mayurrawte/httpx-debug/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/mayurrawte/httpx-debug/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/mayurrawte/httpx-debug/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/mayurrawte/httpx-debug/releases/tag/v0.1.0
