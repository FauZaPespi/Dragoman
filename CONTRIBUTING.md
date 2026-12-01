# Contributing

Thanks for helping. Small, focused pull requests are the easiest to review.

Start with the [development guide](docs/dev/development.md): setup, code layout, tests, and how to change a prompt without breaking the rest.

## Pull requests

- The API stays dependency-free: Python standard library only.
- Every behavior change comes with a test. Bug fixes add a test that fails before the fix.
- `PYTHONPATH=src python -m unittest discover -s tests` and `ruff check .` pass.
- Prompt changes include live test and benchmark results, before and after.
- User-visible changes get a line in `CHANGELOG.md` under `Unreleased`.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org) (`feat:`, `fix:`, `docs:`...).

## Issues and labels

- One problem per issue, with what happened, what you expected and how to reproduce it. The templates ask for exactly that.
- Every issue gets one type label (`bug`, `enhancement`, `documentation`) and one `area:` label. `priority:high` is for wrong output or data loss. `breaking` marks anything that changes the API or the config. Labels are defined in `.github/labels.yml`.
- Security problems never go in public issues: see [SECURITY.md](SECURITY.md).
