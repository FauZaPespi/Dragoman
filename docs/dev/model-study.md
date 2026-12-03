# Study: a model of our own

Question from the maintainer (2026-12-02): instead of a general 4B model, could Dragoman ship a smaller model, derived from an existing one, trimmed and trained for its two jobs (Markdown translation, insult moderation)?

This page separates what was **measured or checked** from what is **expected and still to measure**. Nothing here is decided.

## Facts

- **Current model.** Qwen3-4B-Instruct-2507, Q4_K_M GGUF, 2.5 GB. 4.0 B parameters, 3.6 B without embeddings (model card).
- **License.** Qwen3-4B-Instruct-2507 and Qwen3-0.6B are Apache-2.0 (Hugging Face model cards). Apache-2.0 allows modifying and redistributing derived weights, with the license text and a notice of the changes.
- **Hardware here.** 12 vCPU Xeon Gold 6154 (AVX-512), 31 GB RAM, no GPU. Training even a 0.6B model on this CPU is not practical; training needs a rented GPU.
- **Speed today.** `bench/article-fr.md` (3,400 characters) to English on 4 threads: 274 to 342 s depending on the load from other services on the machine.
- **N-gram speculative decoding** (`--spec-type ngram-mod`, built into the pinned llama-server, no extra model): 5.5 % of drafted tokens accepted; 308 → 251 s and 342 → 317 s, within the noise between two identical runs (308 vs 342 s). Not worth enabling: a translation rarely repeats its own output.
- **A small official draft model exists:** `Qwen/Qwen3-0.6B-GGUF`, one file, Q8_0, 639 MB.

## Options, cheapest first

| # | Option | Training | Expected gain | Risk | Next step |
|---|---|---|---|---|---|
| 1 | Speculative decoding with Qwen3-0.6B as draft model (`-md`) | none | unknown, to measure; output quality unchanged by design | the draft may share too little with the 2507 model; extra CPU per token | download the 639 MB file, A/B on the benchmark article |
| 2 | Smaller moderation model (0.6B or 1.7B) in its own llama-server | none, or a small LoRA | moderation is one short answer, prompt reading dominates; a smaller model reads faster | accuracy: must stay 12/12 on `bench/comments.json` and the live tests | run the moderation benchmark against Qwen3-0.6B / 1.7B as they are |
| 3 | Distillation: fine-tune Qwen3-1.7B (or 0.6B) with LoRA on translations made by the 4B (or a bigger model), kept only when Dragoman's own checks pass (links, code, placeholders, names) | GPU hours (rented) | on CPU, generation speed follows model size in memory; 1.7B Q4 is less than half of 4B Q4, so roughly 2× is plausible, **not measured** | quality loss on 17 languages; needs a held-out test set and human reading | build the dataset from real articles first, it is useful for any later option |
| 4 | Trimming the model (removing layers, unused vocabulary) | needs retraining after | vocabulary: small (embeddings are 0.4 B of 4 B); layers: larger but quality drops sharply without retraining | high, and option 3 gives a smaller model more safely | not recommended as a first step |

## Recommendation

Start with 1 and 2. They need no training, are one compose flag each, and are measured with the existing benchmark. Collect the dataset for 3 in parallel: translations that passed every check, plus the moderation verdicts that were reviewed. Decide on 3 once numbers from 1 and 2 are in and if CPU speed is still the main complaint (the GPU option of #16 is the other route).

## Measured (2026-12-02)

Test llama-server limited to 4 CPUs on the production host (Xeon Gold 6154), started only when production was idle, each run twice.

- **Option 1, draft model.** Qwen3-0.6B Q8_0 with `-md --spec-type draft-simple` on the benchmark article: 379 s and 468 s against 383 s and 258 s without. About 69 % of drafted tokens are accepted (mean run 3.1), but computing the draft on the same CPU costs what it saves. No gain on CPU; not adopted. It may still help on a GPU (#16).
- **Option 2, 0.6B for moderation.** The 4B got 12/12 (median 2.1 s). Qwen3-0.6B, used as it is, returned an empty answer on the first comment, which Dragoman reports as a model error. It cannot replace the 4B without fine-tuning.

So neither option without training helps on this hardware. Speed now comes from a GPU (#16) or from option 3, which needs the answers below.

## Plan (decided 2026-12-03)

Hardware: an RTX 2060 SUPER (8 GB) on a Windows PC, no rented GPU. The T400 (2 GB) is too small to train on. A smaller model only helps because it is smaller: skills like reasoning or search cannot be cut out of the weights, so the plan teaches a small model our two tasks from examples made by the 4B (distillation).

1. **Check the PC.** Run llama.cpp with CUDA on the 2060 SUPER and time the benchmark article. This also gives #16 its first GPU numbers.
2. **Moderation first** (smaller, easier to judge). The 4B labels a large set of comments (`ok`, `criticism`, `insult`, ...) on the PC. A few hundred are checked by hand and kept aside as the test set; they never go into training. Fine-tune Qwen3-0.6B with QLoRA (fp16, Turing has no bf16), export to GGUF. It stays in llama-server, so Dragoman gains no runtime dependency. Accepted only if it matches the 4B on the test set and stays 12/12 on `bench/comments.json`.
3. **Translation next.** Same method on Qwen3-1.7B: the 4B translates real texts and only outputs that pass Dragoman's checks (links, code, placeholders, names) are kept. Accepted only if a held-out set reads as well as the 4B, checked by hand in the main languages.
4. **Publish** on Hugging Face with the Apache-2.0 notice and a link to Dragoman, and add a compose option to choose the model. The 4B stays the default until the small models pass.

Limits: the student learns the 4B's mistakes as well, hence the hand-checked test sets. Source texts and comments for the datasets must have a license that allows it.
