# API

JSON in, JSON out. POST routes need `Authorization: Bearer <token>`. Bodies are limited to 512 KB.

## POST /v1/translate

```json
{"text": "# Bonjour\n\nUn [lien](https://example.com).", "source": "fr", "target": "en"}
```

| Field | | |
|---|---|---|
| `text` | required | Markdown or plain text |
| `source` | required | Language code, see `/v1/languages` |
| `target` | required | Language code |
| `keep` | optional | Names to copy exactly, never translate: your product, project or brand names. Up to 200, each 1 to 100 characters. Example: `["NosProject", "fauza.dev"]` |

Answer: `{"text": "# Hello\n\nA [link](https://example.com)."}`

The request waits until the translation is done: about 3 minutes for 500 words on 6 CPU threads. Use a long client timeout and call it from a background job, not from a web request.

What the service guarantees:
- Fenced code blocks (```` ``` ```` and `~~~`) are copied as they are, never sent to the model.
- Line breaks between paragraphs are kept.
- Long paragraphs are cut on line breaks, then on sentence ends, so no request overflows the model's context.
- Every link and image URL, `<autolink>`, reference definition (`[1]: https://...`), HTML `href`/`src` and inline code span in the answer is the same as in the input. If the model changes one, Dragoman retries once with temperature 0, then answers `422 link_mismatch`.
- Every name in `keep` that appears in the input appears as many times in the answer, unchanged (case-sensitive). Without `keep`, a small model may translate a name that looks like words, such as NosProject into OurProject.
- An answer cut off by the token limit is never returned: Dragoman retries with twice the budget, then answers `422 too_long`.

## POST /v1/moderate

```json
{"text": "t'es vraiment un con"}
```

Answer: `{"verdict": "insult"}` or `{"verdict": "ok"}`. Only the first 4,000 characters are read.

`insult` means it insults or demeans a person or group, uses slurs, harasses or threatens. Harsh criticism of the work is `ok`. Moderation goes ahead of queued translations and takes 1 to 2 seconds.

## GET /health

No token. Query strings and a trailing slash are ignored on every route. `{"ok": true, "model": true, "queued": 0, "version": "0.1.0"}`. `model` is false while the model loads or if `llama-server` is down. `queued` counts jobs waiting behind the current one.

## GET /v1/languages

No token. `{"languages": {"fr": "French", "en": "English", ...}}`

## Errors

Every error has the shape `{"error": "<code>", "detail": "<human readable>"}`.

| Status | `error` | When | Retry? |
|---|---|---|---|
| 400 | `bad_request` | Missing or empty `text`, missing `source`/`target`, invalid JSON, unknown language | no |
| 401 | `unauthorized` | Missing or wrong token | no |
| 404 | `not_found` | Unknown route | no |
| 411 | `length_required` | No `Content-Length` header | no |
| 413 | `too_large` | Body over 512 KB | no |
| 422 | `link_mismatch` | The model kept changing a URL or inline code | maybe, it is random |
| 422 | `too_long` | The text or its translation does not fit the model | no, lower `--chunk-chars` |
| 502 | `model_unavailable` | `llama-server` failed or is unreachable | yes |
| 503 | `model_loading` | The model is still loading | yes, after `Retry-After` |
| 503 | `busy` | The queue is full (`--max-queue`) or the server is stopping | yes, after `Retry-After` |
| 504 | `model_timeout` | No answer within 15 minutes | yes |

## Logs

One line per request: method, route, status, duration and queue length. Bodies and tokens are never logged.
