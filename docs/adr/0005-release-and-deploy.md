# 5. Releases with semantic-release; deploy to Cloudflare from CI only

Status: accepted (v1)

## Context

The goal: every merge to `main` cuts a release with a changelog entry, versions
stay below 1.0.0, and each release is deployed to Cloudflare and smoke-tested by CI, never
from a developer machine. The repo is Python plus a Next.js UI.

## Decision

- `semantic-release` (Node) runs in `release.yml` after CI passes on `main`. The
  `@semantic-release/exec` plugin bumps `pyproject.toml` with `uv version`; `@semantic-release/git`
  commits it with `CHANGELOG.md`. A breaking change bumps the minor version, and a `v0.1.0` tag
  is created on the first run, so versions stay below 1.0.0. Registry publishing is not
  configured yet.
- Commit subjects are checked in CI by `scripts/check_commits.py` (no Node toolchain needed
  for the Python side).
- The API runs in a Cloudflare Container (the same `Dockerfile` as compose) behind a small
  Worker (`deploy/api/`); one named instance keeps live events in one process (ADR 0003). The
  UI runs on Workers through the OpenNext adapter (`web/`). Nothing in the app depends on the
  Workers runtime.
- The deploy job skips with a notice when `CLOUDFLARE_API_TOKEN` or `CLOUDFLARE_ACCOUNT_ID` is
  missing. Containers need the Workers Paid plan, and the token needs edit rights on Workers
  Scripts, Containers and Durable Objects; a failed `wrangler deploy` fails its own step with
  Cloudflare's error code instead of surfacing later as an empty URL in the smoke test. After deploying it runs `scripts/smoke.sh` (health, one run end to end, leaderboard,
  the three UI pages) and appends a warning to the GitHub release if anything fails.
  Cloudflare rolls a new container image out after `wrangler deploy` returns, so the smoke
  test first waits until `GET /health` reports the release's version; otherwise it would test
  the previous image.
- The deployed demo runs on the scripted fake model and spends no tokens, unless the three
  real-model secrets are set; it is always behind the quotas of ADR 0006.

## Consequences

- Without a `SHOOTOUT_DATABASE_URL` secret the container stores runs in SQLite inside the
  container, which resets when the container sleeps. With it, runs live in Postgres on Neon
  (ADR 0007).
- The README numbers and demo are refreshed by a job after each release and committed with
  `[skip ci]`.
