# How it works

```mermaid
flowchart LR
    C[Your app] -- "POST /v1/translate<br>POST /v1/moderate" --> A
    subgraph Dragoman
      A[HTTP API<br>auth, validation] --> Q[(Priority queue)]
      Q -- "moderation first" --> W[Workers<br>--parallel]
    end
    W -- "/v1/chat/completions" --> L[llama-server<br>Qwen3 4B, CPU]
```

**Workers and preemption.** A CPU model is fastest doing one thing at a time: two parallel requests each run at half speed. So every job goes into a priority queue, and `--parallel` workers (1 by default, one llama-server slot each) take the most urgent one. Moderation (priority 0) passes before translation (priority 10); jobs of the same priority run in arrival order.

A translation is a resumable `Job`: it keeps its finished chunks. When a job is submitted and every worker is busy with a less urgent one, `submit()` sets that job's `pause` event. With `--preempt now` the translation streams its answer from llama-server and closes the connection as soon as `pause` is set, which makes llama-server stop generating; the text written so far is kept and sent back as the start of the assistant message when the job resumes (llama-server's assistant prefill), so only the prompt is read again. With `--preempt chunk` it stops at the next chunk boundary. The worker puts the paused job back in the queue with its original sequence number, so it resumes before the translations that arrived after it. A chunk is paused at most twice (`MAX_RESTARTS`) so it always ends.

Between chunks a translation also checks that its caller is still connected (`MSG_PEEK` on the socket), and stops if not. On SIGTERM, waiting jobs get `503`, running ones get `--grace` seconds, then `abort()` stops them and they answer `503` too.

**Translation pipeline.**
1. Split the Markdown into prose and code blocks, fenced or indented (CommonMark: after a blank line and outside a list, where indentation continues the item). Code is kept as it is.
2. Cut prose on blank lines into chunks of at most 2,500 characters, so a long article never overflows the model's context.
3. Translate each chunk with a prompt that asks to keep the Markdown. Leading and trailing whitespace is put back afterwards, so paragraphs stay separated.
4. Compare the link and image URLs, inline code and placeholders (`{name}`, `%s`...) of each chunk with the original. On a difference, retry at temperature 0; on a second difference, fail with `422`.

**Moderation.** One request with four worked examples, and a JSON schema that only allows `{"verdict": "ok"}` or `{"verdict": "insult"}`, so the answer is always parseable.

**Why llama.cpp and not Ollama?** `llama-server` already speaks the OpenAI chat API, supports JSON schemas, and is one binary. Dragoman only adds what is specific to the job.

## Code map

| File | |
|---|---|
| `src/dragoman/server.py` | HTTP routes, auth, CLI options |
| `src/dragoman/engine.py` | Priority queue, prompts, calls to llama-server |
| `src/dragoman/markdown.py` | Splitting Markdown, link checks |
| `tests/test_unit.py` | Tests against a fake llama-server, no model needed |
| `tests/test_live.py` | Tests against the real model |
| `bench/` | Model comparison |
