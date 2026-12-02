# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com) and the project uses [Semantic Versioning](https://semver.org).

## [Unreleased]

## [0.4.0] - 2026-12-02

### Added
- Optional GPU override files, `compose.gpu-nvidia.yaml` (CUDA) and `compose.gpu-vulkan.yaml`, with `GPU_LAYERS`. Not yet verified on real hardware (#16).
- Placeholders are checked like URLs: `{name}`, `{0}`, `{{ name }}`, `${name}` and printf tokens (`%s`, `%1$d`, `%(name)s`, `%.2f`, `%@`). A translation that loses or changes one is retried, then refused with `422 link_mismatch` (#18).
- `"source": "auto"` on `/v1/translate`: the language is detected on the first 500 characters of prose, and the answer says which one (`"source": "fr"`). 10 of 10 test sentences in 10 languages were detected right (#15).
- `style` on `/v1/translate`: `no_em_dash`, `formal`, `informal`, a fixed list so the prompt cannot be hijacked. Em dashes the model still writes between words become commas (#29).
- `POST /v1/translate/batch`: up to 500 short strings in one request, with per-string results and errors. Grouping strings into one model call was measured slower than one short call each, so each string is its own call (#19).

### Fixed
- `--max-queue` now counts each kind of job apart: a backlog of translations no longer refuses moderations with `503`.
- An unreadable answer from the model during a job was reported as `400 bad_request`; it is `502 model_unavailable`.
- A text ending with a code block lost its last line break.
- Indented code blocks (4 spaces or a tab, after a blank line, outside lists) are no longer sent to the model (#14).

### Documentation
- Calling Dragoman from another Docker Compose project: a shared external network and a fixed container name, instead of joining `dragoman_default` (#20).

## [0.3.0] - 2026-12-02

### Added
- `--parallel` (`PARALLEL` in `.env`): jobs run at the same time, one model slot each. `1` (default) suits a small CPU server; a bigger machine can run moderation and translation side by side.
- `--preempt now|chunk|off`: when every worker is busy, a moderation pauses the running translation (at once, or after the current chunk), which resumes from where it stopped, ahead of the translations that came after it. A chunk is paused at most twice, so translations always finish (#17).
- `/health` lists the jobs started and not finished: `running: [{"kind", "since", "chunk", "chunks", "paused"}]`, never the text. A log line is written when a job starts, is paused or resumes (#28).
- `--grace` (default 30 s): on SIGTERM, running jobs get that long to finish, then answer `503`. Compose waits 40 s before killing the container (#11).

### Changed
- The model server is started with an explicit number of slots (`-np`) and 8192 tokens of context per slot.
- Translations are streamed from llama-server, so a paused or abandoned one stops generating at once.

### Fixed
- A moderation waited for the whole running translation, often minutes; it now answers in seconds (#17).
- A job whose caller has closed its connection is dropped before it starts, and a running translation stops at the next chunk, instead of translating for nobody (#13).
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
