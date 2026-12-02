# Troubleshooting

**A translation seems stuck.** `GET /health` shows it under `running`, with `chunk` of `chunks` done and whether it is `paused` for a moderation. The log has a line when a job starts, pauses and resumes.

**`curl: (7) Failed to connect` or `connection reset` right after starting.** The model takes 10 to 60 seconds to load. Wait until `docker compose ps` shows `healthy`, or `/health` answers `"model": true`.

**`401 unauthorized`.** The header must be exactly `Authorization: Bearer <token>`, with the token from `.env`. After changing `.env`, run `docker compose up -d` again.

**`503 busy`.** More than 32 jobs of the same kind (moderations, or translations) are waiting. Slow down, or raise `--max-queue` if you know your batches.

**`504 model_timeout` on long articles.** One chunk took over 15 minutes, usually because the machine is overloaded. Lower `THREADS` competition (other heavy services) or `--chunk-chars`.

**`fetch failed` / `HeadersTimeoutError` from Node after exactly 5 minutes.** Node's built-in `fetch` stops waiting for headers after 5 minutes. Use an `undici` dispatcher with `headersTimeout: 0`, see [Use it in your app](use-in-your-app.md#javascript--typescript-node-18-deno-bun). Dragoman logs `client went away` for those requests.

**`422 too_long`.** A single sentence is longer than the model can take. Lower `--chunk-chars`, or split the text yourself.

**`422 link_mismatch`.** The model changed a URL or a piece of inline code twice. Retrying once often works. If a page always fails, open an issue with the text (remove anything private).

**The container is killed (`exit 137`).** Out of memory. The model needs about 5 GB; give Docker more, or close other services.

**Translations are slower than the benchmarks.** Check `THREADS` (default 4), and that no other heavy process runs. The [benchmarks](../dev/benchmarks.md) use 6 threads of a Xeon Gold 6154.

**The translation is wrong or odd.** Small models make mistakes, especially outside French and English. Keep a way for a human to fix a translation in your app.

Still stuck? [Open an issue](https://github.com/FauZaPespi/Dragoman/issues/new/choose) with your install method, `dragoman --version` and the logs (`docker compose logs api`), with the token removed.
