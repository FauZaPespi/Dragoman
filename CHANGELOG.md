# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com) and the project uses [Semantic Versioning](https://semver.org).

## [Unreleased]

### Fixed
- A client that went away before its answer (timeout, restart) logged a traceback and a false 500; it is now one warning line.

### Documentation
- Node's built-in `fetch` gives up after 5 minutes without response headers: the JavaScript example shows the `undici` dispatcher to use for long translations.

## [0.2.0] - 2026-12-01

### Added
- `keep` on `/v1/translate`: names that must never be translated (product, project, brand names). They are given to the model and checked after translation like URLs, with one retry. Found in production: "NosProject" came back as "OurProject".

## [0.1.1] - 2026-12-01

### Changed
- The PyPI package is named `dragoman-server` (`dragoman` is taken); the command is still `dragoman`.

## [0.1.0] - 2026-12-01

First public release.

### Changed
- `source` and `target` are required on `/v1/translate`.
- The llama.cpp image is pinned to `server-b12855`.
- The API image is published as `ghcr.io/fauzapespi/dragoman` (amd64 and arm64); compose pulls it instead of building.

### Fixed
- A translation cut off by the token limit was returned as a success.
- A paragraph longer than `--chunk-chars` was sent whole and could overflow the context.
- An invalid `Content-Length` crashed the request handler.
- Code fences closed on the wrong marker (CommonMark rules now).
- Autolinks, reference links, HTML `href`/`src` and inline code were not checked after translation.
- Routes failed with a query string or a trailing slash.

### Added
- `POST /v1/translate`: Markdown-aware translation between 17 languages. Code blocks are never sent to the model, long texts are cut on paragraph breaks, links and image URLs are checked.
- `POST /v1/moderate`: insult detection for comments, with few-shot examples (12/12 on the benchmark set).
- One worker with a priority queue: moderation goes before queued translations.
- Three install paths: Docker Compose, `install.sh` (builds llama.cpp, systemd service), pip.
- Typed errors (`503 model_loading`, `503 busy`, `504 model_timeout`, `422 too_long`) with `Retry-After` where a retry helps.
- A bounded queue (`--max-queue`), an access log without bodies, and a clean stop on SIGTERM.
- Model benchmark (`bench/`) comparing Qwen3 4B, Gemma 3 4B and Llama 3.2 3B.
