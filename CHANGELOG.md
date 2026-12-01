# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com) and the project uses [Semantic Versioning](https://semver.org).

## [Unreleased]

### Added
- `POST /v1/translate`: Markdown-aware translation between 16 languages. Code blocks are never sent to the model, long texts are cut on paragraph breaks, links and image URLs are checked.
- `POST /v1/moderate`: insult detection for comments, with few-shot examples (12/12 on the benchmark set).
- One worker with a priority queue: moderation goes before queued translations.
- Three install paths: Docker Compose, `install.sh` (builds llama.cpp, systemd service), pip.
- Model benchmark (`bench/`) comparing Qwen3 4B, Gemma 3 4B and Llama 3.2 3B.
