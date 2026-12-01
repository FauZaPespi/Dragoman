# Contributing

Thanks for helping. Small, focused pull requests are the easiest to review.

## Setup

```sh
git clone https://github.com/FauZaPespi/dragoman && cd dragoman
python3 -m venv .venv && . .venv/bin/activate
pip install -e . ruff
PYTHONPATH=src python -m unittest discover -s tests   # no model needed
```

To test against a real model, start the stack (`docker compose up -d`) and run:

```sh
DRAGOMAN_TEST_URL=http://127.0.0.1:8090 DRAGOMAN_TEST_TOKEN=... python -m unittest tests.test_live
```

## Rules

- The API stays dependency-free: Python standard library only.
- Every behavior change comes with a test. Model-free tests go in `tests/test_unit.py`, using the fake llama-server.
- Changing a prompt? Run `bench/bench.py` and the live tests, and put the before/after numbers in the PR.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org) (`feat:`, `fix:`, `docs:`...).
