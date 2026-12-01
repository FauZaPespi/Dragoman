# Notes for coding agents

Read [docs/dev/development.md](docs/dev/development.md) and [docs/dev/architecture.md](docs/dev/architecture.md) first. Usage for end users is summarized in [llms.txt](llms.txt).

- Python 3.10+, standard library only in `src/dragoman/`. Do not add runtime dependencies.
- Run `PYTHONPATH=src python -m unittest discover -s tests` and `ruff check . && ruff format --check .` before proposing a change. Unit tests use a fake llama-server; they need no model.
- Every behavior change needs a test in `tests/test_unit.py`. Bug fixes add a test that fails first.
- Prompts are in `src/dragoman/engine.py`. Do not change them without running the live tests and `bench/bench.py`; never copy benchmark comments into `SHOTS`.
- Errors callers can act on are typed exceptions in `engine.py`, mapped to HTTP statuses only in `server.py`. Update the error table in `docs/guide/api.md` when you add one.
- Never log request bodies or tokens.
- User-visible changes get a `CHANGELOG.md` line under `Unreleased`. Commits follow Conventional Commits.
