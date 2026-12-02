#!/usr/bin/env sh
# dragoman installer (no Docker). Linux and macOS.
#   sh install.sh                 install or update
#   sh install.sh --service       also start it on boot (systemd --user, Linux)
#   sh install.sh --uninstall
# Env: DRAGOMAN_HOME (default ~/.local/share/dragoman), DRAGOMAN_THREADS (default: half the cores), LLAMA_TAG.
set -eu

DRAGOMAN_HOME="${DRAGOMAN_HOME:-$HOME/.local/share/dragoman}"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
LLAMA_TAG="${LLAMA_TAG:-v1.1.0}"
MODEL_FILE="Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
MODEL_URL="https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/$MODEL_FILE"
MODEL_SHA256="3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
SRC_DIR="$(cd "$(dirname "$0")/.." && pwd)"

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }
cores() { getconf _NPROCESSORS_ONLN 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4; }
sha()  { if have sha256sum; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }

SERVICE=0
for a in "$@"; do case "$a" in
  --service) SERVICE=1 ;;
  --uninstall)
    if have systemctl; then systemctl --user disable --now dragoman dragoman-llama 2>/dev/null || true
      rm -f "$HOME/.config/systemd/user/dragoman.service" "$HOME/.config/systemd/user/dragoman-llama.service"; fi
    rm -rf "$DRAGOMAN_HOME" "$BIN_DIR/dragoman" "$BIN_DIR/dragoman-up"; say "removed"; exit 0 ;;
  -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
  *) die "unknown option: $a" ;;
esac; done

have python3 || die "python3 (3.10+) is required"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "python3 3.10+ is required"
have curl || die "curl is required"
mkdir -p "$DRAGOMAN_HOME/models" "$BIN_DIR"

# 1. llama-server: reuse one on PATH, otherwise build it.
LLAMA="$(command -v llama-server || true)"
if [ -z "$LLAMA" ]; then
  LLAMA="$DRAGOMAN_HOME/llama.cpp/build/bin/llama-server"
  if [ ! -x "$LLAMA" ]; then
    if [ "$(uname)" = Darwin ] && have brew; then
      say "installing llama.cpp with Homebrew"; brew install llama.cpp; LLAMA="$(command -v llama-server)"
    else
      have git && have cmake && (have c++ || have g++ || have clang++) \
        || die "llama-server not found. Install git, cmake and a C++ compiler (Debian/Ubuntu: sudo apt install git cmake build-essential), or put llama-server on PATH"
      say "building llama.cpp $LLAMA_TAG (a few minutes)"
      rm -rf "$DRAGOMAN_HOME/llama.cpp"
      git clone -q --depth 1 --branch "$LLAMA_TAG" https://github.com/ggml-org/llama.cpp "$DRAGOMAN_HOME/llama.cpp"
      cmake -S "$DRAGOMAN_HOME/llama.cpp" -B "$DRAGOMAN_HOME/llama.cpp/build" -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF \
        -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DBUILD_SHARED_LIBS=OFF >/dev/null
      cmake --build "$DRAGOMAN_HOME/llama.cpp/build" --target llama-server -j "$(cores)" >/dev/null
    fi
  fi
fi
say "llama-server: $LLAMA"

# 2. Model, checked against its known hash.
M="$DRAGOMAN_HOME/models/$MODEL_FILE"
if [ ! -f "$M" ] || [ "$(sha "$M")" != "$MODEL_SHA256" ]; then
  say "downloading $MODEL_FILE (2.5 GB)"
  curl -fL --progress-bar -C - -o "$M.part" "$MODEL_URL"
  [ "$(sha "$M.part")" = "$MODEL_SHA256" ] || { rm -f "$M.part"; die "model checksum mismatch, download again"; }
  mv "$M.part" "$M"
fi

# 3. The API, in its own virtualenv.
say "installing the API"
python3 -m venv "$DRAGOMAN_HOME/venv"
"$DRAGOMAN_HOME/venv/bin/pip" install -q --disable-pip-version-check --upgrade "${DRAGOMAN_PACKAGE:-$SRC_DIR}"
ln -sf "$DRAGOMAN_HOME/venv/bin/dragoman" "$BIN_DIR/dragoman"

# 4. Config and a launcher that starts both processes.
[ -f "$DRAGOMAN_HOME/env" ] || { umask 077; cat > "$DRAGOMAN_HOME/env" <<CFG
API_TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
DRAGOMAN_PORT=8090
DRAGOMAN_THREADS=${DRAGOMAN_THREADS:-$(( $(cores) / 2 > 0 ? $(cores) / 2 : 1 ))}
DRAGOMAN_LLAMA_URL=http://127.0.0.1:8091
# Jobs at the same time; give the model 8192 tokens per job: DRAGOMAN_CONTEXT = 8192 x DRAGOMAN_PARALLEL
DRAGOMAN_PARALLEL=1
DRAGOMAN_CONTEXT=8192
CFG
}
cat > "$BIN_DIR/dragoman-up" <<RUN
#!/usr/bin/env sh
# Starts llama-server and the API in the foreground. Ctrl+C stops both.
set -a; . "$DRAGOMAN_HOME/env"; set +a
"$LLAMA" -m "$M" -t "\$DRAGOMAN_THREADS" -np "\${DRAGOMAN_PARALLEL:-1}" -c "\${DRAGOMAN_CONTEXT:-8192}" --host 127.0.0.1 --port 8091 --log-disable &
LLAMA_PID=\$!
trap 'kill \$LLAMA_PID 2>/dev/null' EXIT INT TERM
"$DRAGOMAN_HOME/venv/bin/dragoman"
RUN
chmod +x "$BIN_DIR/dragoman-up"

if [ "$SERVICE" = 1 ]; then
  have systemctl || die "--service needs systemd; run dragoman-up instead"
  U="$HOME/.config/systemd/user"; mkdir -p "$U"
  cat > "$U/dragoman-llama.service" <<UNIT
[Unit]
Description=dragoman model (llama-server)
[Service]
Environment=DRAGOMAN_PARALLEL=1 DRAGOMAN_CONTEXT=8192
EnvironmentFile=$DRAGOMAN_HOME/env
ExecStart=$LLAMA -m $M -t \${DRAGOMAN_THREADS} -np \${DRAGOMAN_PARALLEL} -c \${DRAGOMAN_CONTEXT} --host 127.0.0.1 --port 8091
Nice=10
Restart=on-failure
[Install]
WantedBy=default.target
UNIT
  cat > "$U/dragoman.service" <<UNIT
[Unit]
Description=dragoman API
Requires=dragoman-llama.service
After=dragoman-llama.service
[Service]
EnvironmentFile=$DRAGOMAN_HOME/env
ExecStart=$DRAGOMAN_HOME/venv/bin/dragoman
TimeoutStopSec=40
Restart=on-failure
[Install]
WantedBy=default.target
UNIT
  systemctl --user daemon-reload
  systemctl --user enable --now dragoman-llama dragoman
  say "running as a service: systemctl --user status dragoman"
fi

say "done. Your API token is in $DRAGOMAN_HOME/env"
[ "$SERVICE" = 1 ] || say "start it with: dragoman-up"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) say "add $BIN_DIR to your PATH";; esac
