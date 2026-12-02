# Install

Three ways, from the simplest to the most hands-on. All of them end with the API on port 8090 and a token you send as `Authorization: Bearer <token>`.

| | Docker Compose | `install.sh` | pip |
|---|---|---|---|
| Needs | Docker | git, cmake, a C++ compiler, Python 3.10+ | Python 3.10+ and your own `llama-server` |
| Builds llama.cpp | no (official image) | yes, a few minutes | no |
| Starts on boot | yes | with `--service` (systemd) | up to you |
| Best for | servers | machines without Docker | existing llama.cpp setups |

## 1. Docker Compose

```sh
git clone https://github.com/FauZaPespi/Dragoman && cd Dragoman
./scripts/download-model.sh
cp .env.example .env            # then set API_TOKEN, e.g. with: openssl rand -hex 24
docker compose up -d
```

The first start takes about a minute while the model loads; `docker compose ps` shows `healthy` when it is ready.

Nothing is built: the API comes from `ghcr.io/fauzapespi/dragoman` (amd64 and arm64) and the model runs in the official llama.cpp server image, pinned to a build the tests ran on (`server-b12855`). To build both yourself instead, with llama.cpp tuned for your exact CPU:

```sh
docker compose -f compose.yaml -f compose.build.yaml up -d --build
```

Update with `git pull && docker compose pull && docker compose up -d`. To stay on one version, set `DRAGOMAN_VERSION=0.2.0` in `.env`.

## 2. install.sh (no Docker)

```sh
git clone https://github.com/FauZaPespi/Dragoman
sh Dragoman/scripts/install.sh            # add --service to start on boot (Linux, systemd --user)
```

It reuses `llama-server` if it is already on your `PATH`, uses Homebrew on macOS, and otherwise builds llama.cpp from source. Then it downloads the model (checksum verified), installs the API in its own virtualenv and writes a config with a fresh token.

| What | Where |
|---|---|
| Config and token | `~/.local/share/dragoman/env` |
| Model | `~/.local/share/dragoman/models/` |
| Commands | `~/.local/bin/dragoman`, `~/.local/bin/dragoman-up` |

Without `--service`, start everything with `dragoman-up` (Ctrl+C stops it). With it: `systemctl --user status dragoman`. To keep a user service running after you log out, run `loginctl enable-linger` once.

Remove everything with `sh Dragoman/scripts/install.sh --uninstall`.

## 3. pip, with your own llama-server

```sh
pip install dragoman-server              # or ./Dragoman from a clone
llama-server -m Qwen3-4B-Instruct-2507-Q4_K_M.gguf -c 8192 --port 8080 &
DRAGOMAN_API_TOKEN=change-me dragoman --llama-url http://127.0.0.1:8080
```

Use a context of at least 8192 tokens (`-c 8192`). Any instruct model works, but the prompts were tuned and tested on Qwen3 4B Instruct 2507; see [benchmarks](../dev/benchmarks.md) before switching.

## Exposing it

Dragoman listens on `127.0.0.1` by default. To reach it from other machines, put it behind a reverse proxy with TLS (Caddy, nginx, Traefik), or on a private network. The token protects every POST route but travels in clear text without TLS.

## GPU (optional, not yet verified)

CPU is the default and the only requirement. If you have a GPU, llama.cpp can run the model on it; Dragoman itself does not change. Add one of the override files:

```sh
docker compose -f compose.yaml -f compose.gpu-nvidia.yaml up -d   # NVIDIA, needs the NVIDIA Container Toolkit
docker compose -f compose.yaml -f compose.gpu-vulkan.yaml up -d   # AMD or Intel through Vulkan (/dev/dri)
```

They switch the model image to the official llama.cpp CUDA or Vulkan build of the same pinned version and offload every layer (`GPU_LAYERS=all`; set a number to offload only part of the model). Check the model's log (`docker compose logs llama`) for the offloaded layers.

With a GPU, one job at a time leaves it mostly idle: try `PARALLEL=2`, so moderation runs next to a translation instead of pausing it.

These files have not been tested on real hardware yet ([#16](https://github.com/FauZaPespi/Dragoman/issues/16)). If you run them, please report your GPU, the log line about offloaded layers and the time for `bench/bench.py`.
