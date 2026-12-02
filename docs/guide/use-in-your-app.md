# Use Dragoman in your app

Dragoman is a plain HTTP API, so any language can call it. This page shows the two calls you need, complete and tested, in JavaScript, Python and PHP. You only need the URL of your Dragoman and its token (from `.env`, or `~/.local/share/dragoman/env` with `install.sh`).

## Before you start: translations are slow

Moderation answers in 1 to 4 seconds, even while a translation runs (it pauses it), so you can call it while a visitor waits. A translation takes minutes (about 3 for 500 words on 6 CPU threads). Never translate inside a web request:

1. Save your content as it is, and show the original language for now.
2. Translate in a background job (a queue worker, a cron, a `setTimeout` after the response), with a long timeout.
3. Store the translation next to the original when it arrives.

If Dragoman answers `503` (`busy` or `model_loading`) or `504`, retry later; the `Retry-After` header says when. Other errors will not go away by retrying, except `422 link_mismatch`, which can succeed on a second try. All errors are listed in the [API reference](api.md#errors).

## JavaScript / TypeScript (Node 18+, Deno, Bun)

`fetch` is built in. **On Node, read the note after the example**: built-in `fetch` stops waiting after 5 minutes, which is shorter than a long translation.

```js
const DRAGOMAN_URL = process.env.DRAGOMAN_URL ?? "http://127.0.0.1:8090";
const DRAGOMAN_TOKEN = process.env.DRAGOMAN_TOKEN;

async function dragoman(path, body) {
  const res = await fetch(DRAGOMAN_URL + path, {
    method: "POST",
    headers: { Authorization: `Bearer ${DRAGOMAN_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(20 * 60 * 1000), // translations can take minutes
  });
  const data = await res.json();
  if (!res.ok) throw new Error(`${res.status} ${data.error}: ${data.detail ?? ""}`);
  return data;
}

const { verdict } = await dragoman("/v1/moderate", { text: "Super article, merci !" });
const { text } = await dragoman("/v1/translate", { text: "## Bonjour", source: "fr", target: "en" });
console.log(verdict, text);
```

**Node and long translations.** Node's `fetch` gives up when response headers take more than 5 minutes (`fetch failed`, `HeadersTimeoutError`), and Dragoman answers only when the whole translation is done. Our own `AbortSignal.timeout` does not change that. For anything longer than a few paragraphs, pass an `undici` dispatcher without that limit (`npm install undici`):

```js
import { Agent } from "undici";

const dispatcher = new Agent({ headersTimeout: 0, bodyTimeout: 0 }); // create once, reuse

await fetch(DRAGOMAN_URL + "/v1/translate", { method: "POST", headers, body, dispatcher, signal: AbortSignal.timeout(20 * 60 * 1000) });
```

Moderation answers in seconds and does not need it.

## Python

Standard library only. With `requests` or `httpx` the shape is the same.

```python
import json
import os
import urllib.request

DRAGOMAN_URL = os.environ.get("DRAGOMAN_URL", "http://127.0.0.1:8090")
DRAGOMAN_TOKEN = os.environ["DRAGOMAN_TOKEN"]


def dragoman(path, body):
    req = urllib.request.Request(
        DRAGOMAN_URL + path,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {DRAGOMAN_TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20 * 60) as res:  # raises HTTPError on 4xx/5xx
        return json.load(res)


verdict = dragoman("/v1/moderate", {"text": "Super article, merci !"})["verdict"]
text = dragoman("/v1/translate", {"text": "## Bonjour", "source": "fr", "target": "en"})["text"]
print(verdict, text)
```

## PHP

Needs the `curl` extension, enabled almost everywhere.

```php
<?php
function dragoman(string $path, array $body): array {
    $ch = curl_init((getenv('DRAGOMAN_URL') ?: 'http://127.0.0.1:8090') . $path);
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => json_encode($body),
        CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . getenv('DRAGOMAN_TOKEN'), 'Content-Type: application/json'],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 20 * 60, // translations can take minutes
    ]);
    $data = json_decode(curl_exec($ch), true);
    $status = curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    if ($status !== 200) {
        throw new RuntimeException("$status {$data['error']}: " . ($data['detail'] ?? ''));
    }
    return $data;
}

$verdict = dragoman('/v1/moderate', ['text' => 'Super article, merci !'])['verdict'];
$text = dragoman('/v1/translate', ['text' => '## Bonjour', 'source' => 'fr', 'target' => 'en'])['text'];
echo "$verdict $text\n";
```

## Anything else

Two POST requests with a JSON body and a `Authorization: Bearer <token>` header:

```sh
curl -s "$DRAGOMAN_URL/v1/moderate"  -H "Authorization: Bearer $DRAGOMAN_TOKEN" -d '{"text": "Super article, merci !"}'
curl -s "$DRAGOMAN_URL/v1/translate" -H "Authorization: Bearer $DRAGOMAN_TOKEN" -d '{"text": "## Bonjour", "source": "fr", "target": "en"}'
```

## Tips

- **Keep the token on your server.** Call Dragoman from your backend, never from a browser: anyone who sees the token can use your CPU.
- **Moderation is a first filter, not a judge.** It catches insults well (12/12 on our test set) but will sometimes be wrong. Keep a way to review or report comments.
- **Translate once, store the result.** The same text gives nearly the same translation; there is no point paying minutes of CPU twice.
- **Check `/health` before a batch.** `model: false` means it is still loading or down.
