# Configuration

## API (`dragoman`)

Every option is a flag or an environment variable.

| Flag | Variable | Default | |
|---|---|---|---|
| | `DRAGOMAN_API_TOKEN` (or `API_TOKEN`) | none, required | Bearer token for POST routes |
| `--host` | `DRAGOMAN_HOST` | `127.0.0.1` | Listen address |
| `--port` | `DRAGOMAN_PORT` | `8090` | Listen port |
| `--llama-url` | `DRAGOMAN_LLAMA_URL` | `http://127.0.0.1:8080` | Where `llama-server` answers |
| `--chunk-chars` | `DRAGOMAN_CHUNK_CHARS` | `2500` | Max characters sent to the model per translation request |
| `--max-queue` | `DRAGOMAN_MAX_QUEUE` | `32` | Jobs allowed to wait; more get `503 busy` |
| `--no-token` | | | Run without a token. Local testing only. |

`dragoman --help` prints the same list.

## Docker Compose (`.env`)

| Variable | Default | |
|---|---|---|
| `API_TOKEN` | none, required | |
| `THREADS` | `4` | Model threads, also its CPU cap. Half your cores is a good start. |
| `PORT` | `8090` | Host port |
| `BIND` | `127.0.0.1` | Host address. `0.0.0.0` exposes it: use TLS then. |
| `MODEL` | `Qwen3-4B-Instruct-2507-Q4_K_M.gguf` | File in `./models` |
| `DRAGOMAN_VERSION` | `latest` | API image tag, e.g. `0.1.0` to pin a version |
| `LLAMA_IMAGE` | `ghcr.io/ggml-org/llama.cpp:server-b12855` | Model server image, pinned to a tested build |

The model container is limited to 6 GB of RAM and a low CPU share, so other services on the machine win when they compete.

## install.sh

| Variable | Default | |
|---|---|---|
| `DRAGOMAN_HOME` | `~/.local/share/dragoman` | Where everything goes |
| `BIN_DIR` | `~/.local/bin` | Where the commands go |
| `DRAGOMAN_THREADS` | half your cores | Saved in the config |
| `LLAMA_TAG` | `v1.1.0` | llama.cpp version to build |

Change settings later in `~/.local/share/dragoman/env`, then restart.
