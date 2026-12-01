# local-translator

Self-hosted Markdown translation and comment moderation on a small local model (llama.cpp, Qwen3 4B Instruct Q4_K_M). No API key, no per-request cost.

## Run

Put `Qwen3-4B-Instruct-2507-Q4_K_M.gguf` (from the unsloth/Qwen3-4B-Instruct-2507-GGUF repo on Hugging Face) in `models/`, then:

```sh
echo "API_TOKEN=$(openssl rand -hex 24)" > .env
docker compose up -d --build
```

`THREADS` (default 6), `PORT` (default 8090) and `MODEL` can be set in `.env`.

## API

All POST routes need `Authorization: Bearer $API_TOKEN`.

| Route | Body | Answer |
|---|---|---|
| `POST /v1/moderate` | `{"text": "..."}` | `{"verdict": "ok" \| "insult"}` |
| `POST /v1/translate` | `{"text": "...", "source": "fr", "target": "en"}` | `{"text": "..."}` |
| `GET /health` | | `{"ok": true, "model": true, "queued": 0}` |

Code blocks are never sent to the model, long texts are cut on paragraph breaks, and a translation that changes a link or image URL is retried once, then refused (422). One request runs at a time; moderation goes ahead of queued translations.

## Tests

```sh
python3 -m unittest tests.test_unit                     # no model needed
LT_URL=http://127.0.0.1:8090 LT_TOKEN=... python3 -m unittest tests.test_live
```

`bench/bench.py` compares models on a real article and 12 comments.
