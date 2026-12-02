# API

JSON in, JSON out. POST routes need `Authorization: Bearer <token>`. Bodies are limited to 512 KB.

## POST /v1/translate

```json
{"text": "# Bonjour\n\nUn [lien](https://example.com).", "source": "fr", "target": "en"}
```

| Field | | |
|---|---|---|
| `text` | required | Markdown or plain text |
| `source` | required | Language code, see `/v1/languages`, or `auto` to detect it. The answer then also has `"source": "<detected code>"`. Detection reads the first 500 characters of prose (code blocks left out) in one short model call; a text already in the target language comes back unchanged. |
| `target` | required | Language code |
| `keep` | optional | Names to copy exactly, never translate: your product, project or brand names. Up to 200, each 1 to 100 characters. Example: `["NosProject", "fauza.dev"]` |
| `style` | optional | House style rules, from a fixed list: `no_em_dash` (no `—`: the model is asked, and any left between two words on a line becomes a comma, except in URLs, code, placeholders and `keep` names; a dash that starts a line, as in dialogue, is left), `formal` or `informal` (how the reader is addressed: vous/tu, Sie/du). Example: `["no_em_dash", "formal"]`. Unknown rules answer `400`. |

Answer: `{"text": "# Hello\n\nA [link](https://example.com)."}`

The request waits until the translation is done: about 3 minutes for 500 words on 6 CPU threads. Use a long client timeout and call it from a background job, not from a web request.

What the service guarantees:
- Fenced code blocks (```` ``` ```` and `~~~`) and indented code blocks (4 spaces or a tab after a blank line, outside lists) are copied as they are, never sent to the model.
- Line breaks between paragraphs are kept.
- Long paragraphs are cut on line breaks, then on sentence ends, so no request overflows the model's context.
- Every link and image URL, `<autolink>`, reference definition (`[1]: https://...`), HTML `href`/`src`, inline code span and placeholder (`{name}`, `{0}`, `{{ name }}`, `${name}`, printf tokens such as `%s`, `%1$d`, `%(name)s`, `%.2f`) in the answer is the same as in the input. A `%` followed by a space or a word (`50 %`, `30%de`) is prose, not a placeholder. If the model changes one, Dragoman retries once with temperature 0, then answers `422 link_mismatch`.
- Every name in `keep` that appears in the input appears as many times in the answer, unchanged (case-sensitive). Without `keep`, a small model may translate a name that looks like words, such as NosProject into OurProject.
- An answer cut off by the token limit is never returned: Dragoman retries with twice the budget, then answers `422 too_long`.

## POST /v1/translate/batch

Many short strings, such as an interface's buttons and labels, in one request.

```json
{"items": {"nav.save": "Enregistrer", "greeting": "Bonjour {name} !"}, "source": "fr", "target": "en"}
```

`items` maps your ids to strings: up to 500, each at most 1,000 characters (longer texts go to `/v1/translate`). `source`, `target`, `keep` and `style` work as on `/v1/translate`; `source` cannot be `auto`. The body limit (512 KB) still applies, so 500 strings of 1,000 non-ASCII characters may need two requests.

Answer, always `200` once the batch has run:

```json
{"items": {"nav.save": "Save", "greeting": "Hello {name}!"}, "errors": {}}
```

A string that fails the checks twice is left out of `items` and listed in `errors` with the same codes as `/v1/translate`, e.g. `{"greeting": {"error": "link_mismatch", "detail": "..."}}`; the others are still translated. Blank strings come back as they are.

Each string is one model call with the usual prompt and checks; on 4 CPU threads, 20 short strings take about 17 s. A batch is one job in the queue: it pauses for moderations like a translation, and `/health` shows its progress as `chunk` of `chunks`. Strings are translated without the others as context, so a word with several meanings may come out in the wrong sense ("Paramètres" gave "Parameters", not "Settings"): review the result once.

## POST /v1/moderate

```json
{"text": "t'es vraiment un con"}
```

Answer: `{"verdict": "insult"}` or `{"verdict": "ok"}`. Only the first 4,000 characters are read.

`insult` means it insults or demeans a person or group, uses slurs, harasses or threatens. Harsh criticism of the work is `ok`. Moderation goes ahead of queued translations and, with the default `--preempt now`, pauses a running one, so it answers in a few seconds even during a long translation: see [scheduling](configuration.md#scheduling) for the waits to expect.

## GET /health

No token. Query strings and a trailing slash are ignored on every route.

```json
{"ok": true, "model": true, "queued": 1, "version": "0.3.0",
 "running": [{"kind": "translate", "since": "2026-12-02T09:30:35Z", "chunk": 3, "chunks": 7, "paused": false}]}
```

`model` is false while the model loads or if `llama-server` is down. `queued` counts jobs waiting to start. `running` lists the jobs started and not finished, oldest first: `kind` is `translate` or `moderate`, `since` is when it started (UTC), `chunk` of `chunks` is how many translation chunks are done, `paused` is true while it makes room for a moderation. It never contains the text.

A caller that closes its connection (timeout, restart) has its job dropped: before it starts, or at the next chunk of a translation. Nothing is answered, and the log says `job dropped`.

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
