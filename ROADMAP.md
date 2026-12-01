# Roadmap

What is planned, roughly in order. Nothing here has a date. Ideas and votes are welcome in the issues.

## Next

**Public Docker image.** Publish the API image to GitHub Container Registry on every release, so the install becomes `docker compose up` with nothing to build.

**Client libraries.** Small, typed wrappers with retries on `503`/`504` and long timeouts set right:
- JavaScript / TypeScript (npm)
- PHP (Composer)
- Python (PyPI, reusing the `dragoman` name with a client module)

**Ready-made packages.** A PyPI release of the server, and a Homebrew formula once the macOS path of `install.sh` is tested.

## Later

**Admin dashboard, off by default.** A small built-in page, in the spirit of Traefik's dashboard: queue length, jobs per hour, average time per job, error rates, model status, and the last errors. Read-only at first.

Why off by default:
- Dragoman is a backend service. Most installs never need a UI, and every page served is attack surface.
- It must stay dependency-free and light: server-rendered HTML from the standard library, no build step.

Why have it at all:
- "Is it stuck or just slow?" is the first question with minutes-long jobs, and today the only answer is the logs.
- It makes the project easier to trust and to demo.

Plan: `--dashboard` (or `DRAGOMAN_DASHBOARD=1`) serves it on the same port under `/dashboard`, protected by the API token, with stats kept in memory (no database). A separate port or a persistent history can come later if people ask.

## Open questions

- Source language detection (`"source": "auto"`).
- Streaming progress for long translations, so callers can show a percentage.
- GPU images (CUDA, Vulkan) for people who have one.
