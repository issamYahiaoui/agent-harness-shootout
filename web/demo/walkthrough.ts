/**
 * Records the captioned walkthrough video (docs/walkthrough.mp4 after `scripts/demo.sh`):
 * the task suite, a live run, a Claude Agent SDK run, a comparison and the leaderboard.
 *
 * Needs a running API and web server (WEB_URL, default http://localhost:3000).
 * Writes demo/out/walkthrough.webm at 1280x800.
 */
import { mkdir, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import { chromium, type Page } from "playwright";

const WEB_URL = (process.env.WEB_URL ?? "http://localhost:3000").replace(/\/+$/, "");
const OUT = fileURLToPath(new URL("./out/", import.meta.url));
const VIEWPORT = { width: 1280, height: 800 };
const RUN_TIMEOUT_MS = 90_000;

/** A caption bar drawn on every page; `window.__caption(text)` changes it. */
const CAPTION_SCRIPT = `
  window.__caption = (text) => {
    let bar = document.getElementById("__caption");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "__caption";
      bar.style.cssText = "position:fixed;left:50%;bottom:28px;transform:translateX(-50%);" +
        "max-width:1000px;padding:12px 20px;border-radius:10px;background:rgba(13,17,23,.88);" +
        "color:#fff;font:500 20px/1.4 Inter,system-ui,sans-serif;z-index:99999;text-align:center;" +
        "box-shadow:0 4px 18px rgba(0,0,0,.3);pointer-events:none";
      document.body.appendChild(bar);
    }
    bar.textContent = text;
  };
  window.addEventListener("DOMContentLoaded", () => {
    const text = sessionStorage.getItem("__caption");
    if (text) window.__caption(text);
  });
`;

async function caption(page: Page, text: string, holdMs: number): Promise<void> {
  await page.evaluate((value) => {
    sessionStorage.setItem("__caption", value);
    (window as unknown as { __caption: (t: string) => void }).__caption(value);
  }, text);
  await page.waitForTimeout(holdMs);
}

/**
 * Clicks Start run and waits for that run to finish. The page auto-starts an example on load,
 * so a summary may already be on screen; waiting for any summary would race against it.
 */
async function startAndFinish(page: Page): Promise<void> {
  const current = page.getByTestId("run-stream");
  const previous = (await current.count())
    ? await current.first().getAttribute("data-run-id")
    : null;
  await page.getByRole("button", { name: "Start run" }).click();
  const fresh = previous
    ? `[data-testid="run-stream"][data-phase="finished"]:not([data-run-id="${previous}"])`
    : '[data-testid="run-stream"][data-phase="finished"]';
  const summary = page.locator(fresh).getByTestId("run-summary");
  await summary.waitFor({ timeout: RUN_TIMEOUT_MS });
  await summary.scrollIntoViewIfNeeded();
}

async function run(page: Page, harness: string, task: string): Promise<void> {
  await page.getByLabel("Harness").selectOption(harness);
  await page.getByLabel("Task").selectOption(task);
  await startAndFinish(page);
}

async function main(): Promise<void> {
  await rm(`${OUT}walkthrough.webm`, { force: true });
  await mkdir(OUT, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH });
  const context = await browser.newContext({
    viewport: VIEWPORT,
    recordVideo: { dir: OUT, size: VIEWPORT },
  });
  await context.addInitScript(CAPTION_SCRIPT);
  const page = await context.newPage();
  try {
    await page.goto(`${WEB_URL}/`);
    await caption(page, "Shootout runs the same ten agent tasks through five harnesses.", 4500);
    await caption(page, "The model is a scripted fake, so the harness is the only variable.", 4500);
    await page.getByLabel("Task").selectOption("open-orders-audit");
    await caption(
      page,
      "This task needs six tool calls: search, three fetches, a note, a read.",
      5000,
    );
    await page.getByLabel("Harness").selectOption("langgraph");
    await caption(page, "Run it through LangGraph and watch each tool call arrive.", 2500);
    await startAndFinish(page);
    await caption(page, "Passed: the checker found A100 and A102 in the final answer.", 5000);
    await caption(
      page,
      "Every run is stored as a C1 trajectory: steps, tokens, stop reason, time.",
      5000,
    );

    await page.goto(`${WEB_URL}/`);
    await caption(
      page,
      "Now the Claude Agent SDK on a short task. It runs the Claude Code CLI.",
      4000,
    );
    await run(page, "claude-agent", "fetch-convert-usd");
    await caption(
      page,
      "Same answer, same tool calls, but the CLI adds about 0.7 s per run.",
      5500,
    );

    await page.getByRole("link", { name: "Compare" }).click();
    await page.getByLabel("Task").selectOption("search-calc-capacity");
    await page.getByLabel("Harness A").selectOption("baseline");
    await page.getByLabel("Harness B").selectOption("openai-agents");
    await caption(page, "Compare runs two harnesses on one task, side by side.", 3500);
    await page.getByRole("button", { name: "Start both" }).click();
    await page.getByTestId("compare-summary").waitFor({ timeout: RUN_TIMEOUT_MS });
    await caption(page, "Same steps and tokens; the difference is the loop's own overhead.", 6000);
    await page.mouse.wheel(0, 500);
    await caption(page, "Each side keeps its full trajectory.", 4000);

    await page.getByRole("link", { name: "Leaderboard" }).click();
    await page.getByTestId("leaderboard").waitFor();
    await caption(
      page,
      "The leaderboard is computed from stored runs: pass rate, p50 and p95.",
      6000,
    );
    await caption(
      page,
      "`shootout leaderboard` rebuilds it from the database in one command.",
      5000,
    );
    await caption(page, "Run it yourself: docker compose up, then open localhost:3000.", 5000);
  } finally {
    const video = page.video();
    await context.close();
    if (video) {
      await video.saveAs(`${OUT}walkthrough.webm`);
      await video.delete();
    }
    await browser.close();
  }
  console.log(`wrote ${OUT}walkthrough.webm`);
}

main().catch((error: unknown) => {
  console.error(error);
  process.exitCode = 1;
});
