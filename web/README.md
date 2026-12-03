# Web UI

The Next.js front end of 🤺 Shootout: start a run and watch its tool calls stream in, compare
two harnesses on one task, and read the leaderboard. It talks to the FastAPI service only
through `lib/api.ts`; every response and every Server-Sent Event is parsed with the Zod
schemas in `lib/schemas.ts`.

| Page           | What it does                                                                                                                                                                   |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `/`            | Pick a harness and a task, start a run, watch each tool call (name, arguments, result or error, duration), then the final answer, stop reason, pass/fail, tokens and duration. |
| `/runs/[id]`   | Permalink of one run, rendered on the server. A run that is still going is followed live.                                                                                      |
| `/compare`     | One task, two harnesses, started together and streamed side by side, then a table of steps, tokens, duration and pass/fail.                                                    |
| `/leaderboard` | Pass rate, p50/p95 latency, mean tokens and steps per harness, from every stored run.                                                                                          |

## Run it

Node 22 and pnpm 10. Start the API first (from the repo root):

```bash
SHOOTOUT_MODEL_DELAY_S=0.3 uv run shootout serve --migrate   # http://localhost:8000
```

Then, in `web/`:

```bash
pnpm install
pnpm dev            # http://localhost:3000
```

| Variable              | When                                         | Default                 | Purpose                                                                                                |
| --------------------- | -------------------------------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------ |
| `NEXT_PUBLIC_API_URL` | build time (inlined into the browser bundle) | `http://localhost:8000` | API address the browser uses (fetch and EventSource).                                                  |
| `INTERNAL_API_URL`    | run time, server only, optional              | `NEXT_PUBLIC_API_URL`   | API address for server components when it differs inside a network, e.g. `http://api:8000` in compose. |

The API must allow the UI's origin in `SHOOTOUT_CORS_ORIGINS` (default `["http://localhost:3000"]`).

## Checks

```bash
pnpm lint && pnpm format:check && pnpm typecheck && pnpm test && pnpm build
```

Tests (Vitest, `tests/`) cover the Zod schemas, the client's parsing and error handling with a
stubbed `fetch`, the SSE event parser, the stream reducer, the compare summary, and the shared
blocks (JSON tree, code, sortable table) against the vendored `public/ink.js`.

`pnpm layout:check` (`e2e/layout.ts`) measures every page at 375, 768 and 1440 px in both
themes with `getBoundingClientRect` and fails on any miss: one left and one right edge for the
brand, section links, heading, intro and every block (the theme switch lines up by its icon);
12 px from heading to intro and 24 px to the content; 16 px inside every block; one centre line
in the header; one height and bottom line for controls in a row; no sideways scroll.

## Demo recording

`pnpm demo` drives the UI with Playwright: a run on `/`, its permalink, a comparison, the
leaderboard. It needs the API and the web server running (`pnpm build && pnpm start`) and
writes to `demo/out/`:

- `demo.webm`: the 1280×800 recording, the source for the README GIF;
- `run.png`, `leaderboard.png`: stills at device scale 2;
- `*-1x.png`: one screenshot per page at device scale 1, for checking the layout (not committed).

Set `WEB_URL`, `DEMO_TASK`, `DEMO_HARNESS`, `DEMO_COMPARE_TASK`, `DEMO_COMPARE_A` or
`DEMO_COMPARE_B` to change what it records, and `PLAYWRIGHT_CHROMIUM_PATH` to use a system
Chromium. To turn the video into a GIF:

```bash
ffmpeg -i demo/out/demo.webm -vf "fps=12,scale=960:-1:flags=lanczos" -loop 0 demo/out/demo.gif
```

## Docker

```bash
docker build --build-arg NEXT_PUBLIC_API_URL=http://localhost:8000 -t shootout-web .
docker run -p 3000:3000 -e INTERNAL_API_URL=http://host.docker.internal:8000 shootout-web
```

The image builds with `output: "standalone"` (set through `NEXT_OUTPUT_STANDALONE=1`) and runs
`node server.js` as a non-root user. A compose service for it:

```yaml
web:
  build:
    context: web
    args:
      NEXT_PUBLIC_API_URL: http://localhost:8000
  environment:
    INTERNAL_API_URL: http://api:8000
  ports:
    - "3000:3000"
  depends_on:
    - api
```

## Cloudflare

Deployed to Cloudflare Workers through the OpenNext adapter (`@opennextjs/cloudflare`), by CI
only. `wrangler.jsonc` names the worker `shootout-web`; `open-next.config.ts` uses no
incremental cache because every page reads live data. `pnpm preview` builds and serves the
worker locally with Wrangler; `pnpm run deploy` (not `pnpm deploy`, which is a pnpm built-in) builds and deploys it and needs
`CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`. OpenNext forces standalone output on its
own, so the Docker setting does not conflict with it. `NEXT_PUBLIC_API_URL` must point at the
deployed API when building for Cloudflare.

## Versions

Next 16.4, React 19.3, Tailwind CSS 4.3, Zod 4.6, ESLint 10, Vitest 5, Playwright 1.63
(matches the preinstalled Chromium build).

TypeScript is pinned to **6.0.x**, not 7.0. Next 16.4 can type-check with TypeScript 7
(`experimental.useTypeScriptCli`), but TypeScript 7 ships no compiler API, and
`typescript-eslint` (used by `eslint-config-next/typescript`) needs that API and declares
`typescript >=4.8.4 <6.1.0`. Move to 7.x when `typescript-eslint` supports it.

## shadcn/ui

`components.json` and `cn()` (`lib/utils.ts`) are set up, so
`pnpm dlx shadcn@latest add <component>` works when the registry is reachable. The pages
themselves use the shared stylesheet's classes (`.btn`, `.chip`, `.select`, `.block`, `.state`)
rather than shadcn/ui components, so every control looks the same as on the sibling sites.

## Look

Black, white and neutral grey only. `styles/ink.css`, `styles/fonts/` and `public/ink.js` are
a vendored shared design system (do not edit them; `bash scripts/sync-ink.sh` downloads the
current versions, see `styles/README.md`). `app/globals.css` imports the stylesheet into
Tailwind's base layer, maps the shadcn/ui tokens onto its variables, and keeps the few
project rules; every gap comes from its spacing scale.

- The site opens dark for every visitor. The theme switch in the header is an icon (a sun in
  dark, a moon in light) wired by `ink.js`; it sets `data-theme="light"` on `<html>` and the
  choice is kept in `localStorage`.
- Code, JSON and tables use the shared blocks (`components/blocks/`): a titled frame with
  "Copy", highlighting by shade and slant, JSON as a folding tree, and tables that sort by any
  header. React renders their markup and calls `window.ink.tokens` and `window.ink.compare`;
  `ink.js` runs before the body exists, so it never changes markup React owns.
- Pass and fail are a shape and a word (`.state.ok`, `.state.fail`), never a colour. Nothing
  moves on its own. `tests/theme.test.ts` fails if a stylesheet gains a colour with a hue.
