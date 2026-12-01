#!/usr/bin/env sh
# Downloads the default model into ./models and checks its SHA-256.
set -eu
F="Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
SUM="3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
cd "$(dirname "$0")/.." && mkdir -p models
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
[ -f "models/$F" ] && [ "$(sha "models/$F")" = "$SUM" ] && { echo "models/$F is already here"; exit 0; }
curl -fL --progress-bar -C - -o "models/$F.part" "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/$F"
[ "$(sha "models/$F.part")" = "$SUM" ] || { rm -f "models/$F.part"; echo "checksum mismatch, try again" >&2; exit 1; }
mv "models/$F.part" "models/$F" && echo "models/$F ready"
