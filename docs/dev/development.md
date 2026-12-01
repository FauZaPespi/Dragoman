# Development

Everything a contributor needs: how the code is laid out, how to run it, how to test a change and how a release is made. For the design itself, read [architecture](architecture.md) first.

## Setup

```sh
git clone https://github.com/FauZaPespi/Dragoman && cd Dragoman
python3 -m venv .venv && . .venv/bin/activate
pip install -e . ruff
```

The API has no runtime dependencies: Python 3.10+ standard library only. Keep it that way; it is what makes `pip install` and the Docker image trivial.

Run it against a model:

```sh
./scripts/download-model.sh
docker compose up -d llama                         # only the model, on the compose network
dragoman --no-token --llama-url http://127.0.0.1:8080
```

The compose file does not publish the model's port. For local work, either run `llama-server` yourself (`llama-server -m models/<file>.gguf -c 8192 --port 8080`), or add `ports: ["127.0.0.1:8080:8080"]` to the `llama` service in a `compose.override.yaml` (ignored by git).

## Layout

| Path | |
|---|---|
| `src/dragoman/server.py` | HTTP routes, auth, validation, error mapping, CLI |
| `src/dragoman/engine.py` | Priority queue, prompts, calls to llama-server, typed errors |
| `src/dragoman/markdown.py` | Splitting Markdown into prose and code, chunking, invariant extraction |
| `tests/test_unit.py` | Fast tests against a fake llama-server |
| `tests/test_live.py` | Tests against the real model |
| `bench/` | Model comparison: real article, 12 comments, `bench.py` |
| `scripts/` | `install.sh` (no-Docker install), `download-model.sh` |
| `docker/` | API image, and a llama.cpp image built from source |
| `assets/` | Logo, banners, colors ([assets/README.md](../../assets/README.md)) |

## Tests

```sh
PYTHONPATH=src python -m unittest discover -s tests        # < 2 s, no model
ruff check . && ruff format --check .
```

`tests/test_unit.py` starts a fake llama-server (`FakeLlama`) that uppercases text, keeps URLs, and can be switched to failure modes (`break_links`, `length`, `context`, `loading`). Every bug fix adds a test there that fails before the fix.

Live tests need a running stack:

```sh
docker compose up -d
DRAGOMAN_TEST_URL=http://127.0.0.1:8090 DRAGOMAN_TEST_TOKEN=<API_TOKEN from .env> \
  PYTHONPATH=src python -m unittest -v tests.test_live      # about 4 minutes
```

They moderate the 12 benchmark comments (all must be right) and translate the full benchmark article (every link kept, every heading translated).

## Changing a prompt

Prompts live in `engine.py`. A prompt change can fix one case and break three others, so:

1. Run the live tests before and after.
2. Run `bench/bench.py` and compare `bench/results/` with the previous outputs; read the translations, not only the numbers.
3. Never add a benchmark comment to the few-shot examples (`SHOTS`): the benchmark would stop measuring anything.
4. Put the before/after numbers in the pull request.

## Adding a language

Add its code and English name to `LANGS` in `engine.py`, then translate a real text both ways with the live stack and read it. If the quality is poor, say so in the pull request rather than adding it silently.

## Code style

- `ruff format` decides formatting; `ruff check` must be clean (rules in `pyproject.toml`).
- Errors that callers can act on are typed exceptions in `engine.py`, mapped to an HTTP status in one place (`server.py`).
- Logs never contain request bodies or tokens.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org): `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`; add `!` for a breaking change.

## Releases

Pushing a `vX.Y.Z` tag runs `.github/workflows/release.yml`: tests, the Docker image for amd64 and arm64 (`X.Y.Z`, `X.Y`, `latest`), the PyPI package through trusted publishing, and a GitHub release whose notes come from `CHANGELOG.md`. Every push to `main` also publishes the image as `edge`.

1. Move the `Unreleased` entries of `CHANGELOG.md` under a new version and date.
2. Bump `__version__` in `src/dragoman/__init__.py` ([SemVer](https://semver.org); before 1.0, a minor bump may break).
3. Commit `chore: release vX.Y.Z`, tag `vX.Y.Z`, push the tag. The workflow refuses a tag that does not match `__version__`.

To work on the API with Docker, build it from your checkout: `docker compose -f compose.yaml -f compose.build.yaml up -d --build`.
