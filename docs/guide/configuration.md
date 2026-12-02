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
| `--max-queue` | `DRAGOMAN_MAX_QUEUE` | `32` | Jobs allowed to wait, per kind (moderations, translations); more get `503 busy` |
| `--parallel` | `DRAGOMAN_PARALLEL` | `1` | Jobs run at the same time. Must match `llama-server --parallel` (`-np`). |
| `--preempt` | `DRAGOMAN_PREEMPT` | `now` | When every worker is busy and a moderation arrives: `now` pauses the running translation at once, `chunk` after the current chunk, `off` never. See [scheduling](#scheduling). |
| `--grace` | `DRAGOMAN_GRACE` | `30` | Seconds running jobs get to finish on SIGTERM before they answer `503` |
| `--no-token` | | | Run without a token. Local testing only. |

`dragoman --help` prints the same list.

## Docker Compose (`.env`)

| Variable | Default | |
|---|---|---|
| `API_TOKEN` | none, required | |
| `THREADS` | `4` | Model threads, also its CPU cap. Half your cores is a good start. |
| `PORT` | `8090` | Host port |
| `BIND` | `127.0.0.1` | Host address. `0.0.0.0` exposes it: use TLS then. |
| `PARALLEL` | `1` | Jobs at the same time, for both the API and the model (one slot of 8192 tokens each) |
| `PREEMPT` | `now` | See `--preempt` |
| `GPU_LAYERS` | `all` | Only with a GPU override file: layers offloaded to the GPU (`all`, `auto` or a number) |
| `LLAMA_IMAGE_GPU` | llama.cpp `server-cuda-b12855` or `server-vulkan-b12855` | Only with a GPU override file |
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
| `DRAGOMAN_PARALLEL` | `1` | Saved in the config; also passed to `llama-server -np` |
| `DRAGOMAN_CONTEXT` | `8192` | Total model context. Keep it at 8192 × `DRAGOMAN_PARALLEL`. |

Change settings later in `~/.local/share/dragoman/env`, then restart.

## Scheduling

Jobs wait in a priority queue: moderation first, then translations in arrival order. `PARALLEL` workers take jobs from it.

**Small server (`PARALLEL=1`, the default).** One job at a time, at full speed. When a moderation arrives during a translation, `PREEMPT` decides:

| `PREEMPT` | The moderation waits | Cost for the translation |
|---|---|---|
| `now` | 2 to 4 seconds | the model reads the chunk's prompt again; the text already written is kept |
| `chunk` | until the current chunk ends, up to about 2 minutes on CPU | none |
| `off` | until the whole translation ends: 256 s in our test | none |

The paused translation resumes before the translations queued after it. Example, with T1 running:

```
before: T1 (running), T2, M1, T3, M2
after:  M1, M2, T1 (paused, resumes here), T2, T3
```

A chunk is paused at most twice; after that it runs to its end, so a stream of comments cannot stop a translation forever.

Measured on 4 CPU threads (Qwen3 4B Q4_K_M) with the benchmark article (3,400 characters, 2 chunks) and a moderation sent during the translation: `off` made the moderation wait 256 s; `now` answered in 2.2 s and 2.3 s for two moderations, and the translation took 318 s instead of 274 s. The text resumed after a pause was the same as without one.

**Bigger server (`PARALLEL=2` or more).** Jobs run side by side, so a moderation finds a free slot and never pauses anything. But on CPU they share the same cores: on the same 4 threads, a moderation running next to a translation took 20 s. Use it when you have the cores (raise `THREADS`) or a GPU. Two slots used 4.3 GB of memory, under the container's 6 GB.
