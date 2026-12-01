<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img alt="Dragoman" src="assets/banner-light.svg" width="720">
  </picture>
</p>

<p align="center">
  <b>Translate Markdown and moderate comments with a small model on your own machine.</b><br>
  No API key, no per-request bill, no text leaving your server.
</p>

<p align="center">
  <a href="https://github.com/FauZaPespi/dragoman/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/FauZaPespi/dragoman/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-2f6f5e"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-2f6f5e">
  <img alt="Runs on CPU" src="https://img.shields.io/badge/runs%20on-CPU-2f6f5e">
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> ·
  <a href="docs/install.md">Install</a> ·
  <a href="docs/api.md">API</a> ·
  <a href="docs/configuration.md">Configuration</a> ·
  <a href="docs/benchmarks.md">Benchmarks</a> ·
  <a href="docs/architecture.md">How it works</a>
</p>

---

Dragoman is a tiny HTTP service in front of [llama.cpp](https://github.com/ggml-org/llama.cpp). Send it a blog post in French, get it back in English with every heading, link, image and code block where it was. Send it a comment, get back `ok` or `insult`. It was built to run a bilingual portfolio on a shared VPS, with no GPU.

```console
$ curl -s localhost:8090/v1/translate -H "Authorization: Bearer $TOKEN" \
    -d '{"text": "## Bonjour\n\nVoir [le projet](https://example.com).", "source": "fr", "target": "en"}'
{"text": "## Hello\n\nSee [the project](https://example.com)."}

$ curl -s localhost:8090/v1/moderate -H "Authorization: Bearer $TOKEN" -d '{"text": "Ton article est nul"}'
{"verdict": "ok"}
```

## Why

- **Markdown stays intact.** Code blocks never reach the model. A translation that changes a link or image URL is retried, then refused, instead of silently breaking your page.
- **Fair queue.** One job at a time, and a comment to moderate goes ahead of a 20-minute translation.
- **Plays nice on shared machines.** CPU, memory and priority caps by default.
- **Small.** The API is under 300 lines of standard-library Python. The model is one 2.5 GB file.

## Quickstart

You need Docker and about 7 GB of free disk.

```sh
git clone https://github.com/FauZaPespi/dragoman && cd dragoman
./scripts/download-model.sh                       # 2.5 GB, checksum verified
cp .env.example .env && sed -i "s/^API_TOKEN=.*/API_TOKEN=$(openssl rand -hex 24)/" .env
docker compose up -d
curl localhost:8090/health                        # ready once the model has loaded, about 15 s
```

No Docker? One script builds llama.cpp, fetches the model and installs a service:

```sh
git clone https://github.com/FauZaPespi/dragoman && sh dragoman/scripts/install.sh --service
```

Already running `llama-server`? Install only the API with `pip install ./dragoman` and point it at your server. All three ways are in [docs/install.md](docs/install.md).

## Speed

On 6 threads of a Xeon Gold 6154, with no GPU:

| Task | Time |
|---|---|
| Moderate one comment | about 1.5 s |
| Translate a 500-word article | about 3 min |
| Load the model | about 11 s |

Slow, but free and unlimited, which is the point for background work. Details and the models we compared are in [docs/benchmarks.md](docs/benchmarks.md).

## Languages

French, English, German, Spanish, Italian, Portuguese, Dutch, Polish, Japanese, Chinese, Korean, Russian, Turkish, Arabic, Ukrainian and Swedish. Quality is best between French and English, which is what the prompts and tests cover.

## Contributing

Bug reports and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first, and report security issues privately as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE). The default model, Qwen3 4B Instruct, is released by Alibaba under Apache 2.0.
