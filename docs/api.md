# API

JSON in, JSON out. POST routes need `Authorization: Bearer <token>`. Bodies are limited to 512 KB.

## POST /v1/translate

```json
{"text": "# Bonjour\n\nUn [lien](https://example.com).", "source": "fr", "target": "en"}
```

| Field | | |
|---|---|---|
| `text` | required | Markdown or plain text |
| `source` | default `fr` | Language code, see `/v1/languages` |
| `target` | default `en` | Language code |

Answer: `{"text": "# Hello\n\nA [link](https://example.com)."}`

The request waits until the translation is done: about 3 minutes for 500 words on 6 CPU threads. Use a long client timeout and call it from a background job, not from a web request.

What the service guarantees:
- Fenced code blocks (```` ``` ```` and `~~~`) are copied as they are, never sent to the model.
- Line breaks between paragraphs are kept.
- Every link and image URL in the answer is the same as in the input. If the model changes one, Dragoman retries once with temperature 0, then answers `422 link_mismatch`.

## POST /v1/moderate

```json
{"text": "t'es vraiment un con"}
```

Answer: `{"verdict": "insult"}` or `{"verdict": "ok"}`. Only the first 4,000 characters are read.

`insult` means it insults or demeans a person or group, uses slurs, harasses or threatens. Harsh criticism of the work is `ok`. Moderation goes ahead of queued translations and takes 1 to 2 seconds.

## GET /health

No token. `{"ok": true, "model": true, "queued": 0, "version": "0.1.0"}`. `model` is false while the model loads or if `llama-server` is down. `queued` counts jobs waiting behind the current one.

## GET /v1/languages

No token. `{"languages": {"fr": "French", "en": "English", ...}}`

## Errors

| Status | `error` | When |
|---|---|---|
| 400 | `bad_request` | Missing or empty `text`, invalid JSON, unknown language |
| 401 | `unauthorized` | Missing or wrong token |
| 404 | `not_found` | Unknown route |
| 413 | `too_large` | Body over 512 KB |
| 422 | `link_mismatch` | The model kept changing a URL |
| 502 | `model_unavailable` | `llama-server` failed or is unreachable |
