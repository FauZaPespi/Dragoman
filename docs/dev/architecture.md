# How it works

```mermaid
flowchart LR
    C[Your app] -- "POST /v1/translate<br>POST /v1/moderate" --> A
    subgraph Dragoman
      A[HTTP API<br>auth, validation] --> Q[(Priority queue)]
      Q -- "moderation first" --> W[Worker]
    end
    W -- "/v1/chat/completions" --> L[llama-server<br>Qwen3 4B, CPU]
```

**One worker.** A CPU model is fastest doing one thing at a time: two parallel requests each run at half speed. So every job goes into a priority queue, and a single worker takes the most urgent one. Moderation (priority 0) passes before translation (priority 10); jobs of the same priority run in arrival order.

**Translation pipeline.**
1. Split the Markdown into prose and fenced code blocks. Code is kept as it is.
2. Cut prose on blank lines into chunks of at most 2,500 characters, so a long article never overflows the model's context.
3. Translate each chunk with a prompt that asks to keep the Markdown. Leading and trailing whitespace is put back afterwards, so paragraphs stay separated.
4. Compare the link and image URLs of each chunk with the original. On a difference, retry at temperature 0; on a second difference, fail with `422`.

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
