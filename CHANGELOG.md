# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.1]

### Added
- `httpx_debug.__version__`, resolved from installed package metadata.
- `py.typed` marker so downstream type checkers pick up the library's type hints (PEP 561).
- Richer PyPI metadata: per-version Python classifiers, `Typing :: Typed`, and Repository/Issues/Changelog project URLs.

### Changed
- `release.yml` split into a test gate → publish job, scoping `id-token: write` to the publish step.
- CI cache keyed on `pyproject.toml` (the lockfile is not committed), removing the `setup-uv` cache warning.

## [0.1.0]

### Added
- `to_curl(request)` — turn an `httpx.Request` into a single-line, secret-redacted curl command.
- `copy(request_or_str)` — copy the curl command to the clipboard (native tools, with an OSC 52 fallback that works over SSH).
- `attach(client, ...)` / `detach(client)` — install failure-aware event hooks on any `httpx.Client`/`AsyncClient`, including SDK-provided clients (OpenAI, Anthropic) via `http_client=`.
- Drop-in `Client` / `AsyncClient` subclasses that additionally capture transport errors (timeouts, connection errors).
- `copy_redact` option — print a redacted command while copying a replayable one to the clipboard.

[Unreleased]: https://github.com/mayurrawte/httpx-debug/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/mayurrawte/httpx-debug/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/mayurrawte/httpx-debug/releases/tag/v0.1.0
