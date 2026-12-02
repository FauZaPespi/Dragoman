# Benchmarks

Measured on 2026-11-30 with `bench/bench.py`: llama.cpp v1.1.0 built for the CPU, 6 threads of an Intel Xeon Gold 6154, no GPU, context 8192. The test set is a real 491-word French blog post with 8 links and images, and 12 comments (6 fine, 6 insults, in French and English, some with misspellings).

| Model (Q4_K_M) | Translate 491 words | Generation | Links kept | Moderation | RAM |
|---|---|---|---|---|---|
| **Qwen3 4B Instruct 2507** | 191 s | 5.0 tok/s | **8/8** | **11/12**, then **12/12** with few-shot | 4.6 GB |
| Gemma 3 4B it | 145 s | 7.1 tok/s | 7/8 | 9/12 | 4.2 GB |
| Llama 3.2 3B Instruct | 141 s | 6.2 tok/s | 8/8 | 10/12 | 3.2 GB |

Reading the outputs:
- **Qwen3 4B** wrote the most natural English, kept every URL and used English punctuation. Its one moderation mistake was flagging harsh criticism ("Ton article est nul") as an insult; four worked examples in the prompt fixed it, without using any of the test comments.
- **Gemma 3 4B** left the title in French, changed a link and flagged three normal comments as insults.
- **Llama 3.2 3B** let two French insults through, which rules it out for moderation.

Qwen3 4B is the default. Moderation takes about 1.5 s per comment; the model loads in about 11 s.

## Run it yourself

```sh
docker compose -f compose.yaml -f compose.build.yaml build llama
# put the .gguf files to compare in ./models, then:
cd bench && python3 bench.py                    # every model in ../models
cd bench && python3 bench.py Model-A.gguf       # just one
```

Translations are saved in `bench/results/` so you can read them, not only count them.

## Moderation during a translation

4 threads, Qwen3 4B Q4_K_M, `bench/article-fr.md` translated to English, a comment moderated 20 s after the start (2026-12-02, release 0.3.0).

| Setup | Moderation | Translation |
|---|---|---|
| `PARALLEL=1`, `PREEMPT=off` (before 0.3.0) | 256 s | 274 s |
| `PARALLEL=1`, `PREEMPT=now`, two moderations | 2.2 s, 2.3 s | 318 s |
| `PARALLEL=2` (two slots, same 4 threads) | 20 s | not slowed by a pause |
