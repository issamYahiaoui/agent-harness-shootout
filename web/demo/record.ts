/**
 * Records the README demo: a run on `/`, its permalink, a comparison, the leaderboard.
 *
 * Needs a running API and web server:
 *   WEB_URL (default http://localhost:3000), DEMO_TASK, DEMO_HARNESS, DEMO_COMPARE_TASK,
 *   DEMO_COMPARE_A, DEMO_COMPARE_B.
 * Writes to demo/out/: demo.webm (1280x800 video), run.png and leaderboard.png (device scale 2),
 * and *-1x.png checks of every page.
 */
import { mkdir, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";

import { chromium, type Browser, type BrowserContext, type Page } from "playwright";

const WEB_URL = (process.env.WEB_URL ?? "http://localhost:3000").replace(/\/+$/, "");
const TASK = process.env.DEMO_TASK ?? "inventory-total-notebook";
const HARNESS = process.env.DEMO_HARNESS ?? "baseline";
const COMPARE_TASK = process.env.DEMO_COMPARE_TASK ?? "fetch-calc-order-total";
const COMPARE_A = process.env.DEMO_COMPARE_A ?? "baseline";
const COMPARE_B = process.env.DEMO_COMPARE_B ?? "pydantic-ai";
const OUT = fileURLToPath(new URL("./out/", import.meta.url));
const VIEWPORT = { width: 1280, height: 800 };
const RUN_TIMEOUT_MS = 60_000;

async function startRun(page: Page, harness: string, task: string): Promise<void> {
  await page.goto(`${WEB_URL}/`);
  await page.getByLabel("Harness").selectOption(harness);
  await page.getByLabel("Task").selectOption(task);
  await page.waitForTimeout(600);
  // The page auto-starts an example; wait for the run started here, not that one.
  const current = page.getByTestId("run-stream");
  const previous = (await current.count())
    ? await current.first().getAttribute("data-run-id")
    : null;
  await page.getByRole("button", { name: "Start run" }).click();
  const fresh = previous
    ? `[data-testid="run-stream"][data-phase="finished"]:not([data-run-id="${previous}"])`
    : '[data-testid="run-stream"][data-phase="finished"]';
  await page.locator(fresh).getByTestId("run-summary").waitFor({ timeout: RUN_TIMEOUT_MS });
}

async function compare(page: Page): Promise<void> {
  await page.goto(`${WEB_URL}/compare`);
  await page.getByLabel("Task").selectOption(COMPARE_TASK);
  await page.getByLabel("Harness A").selectOption(COMPARE_A);
  await page.getByLabel("Harness B").selectOption(COMPARE_B);
  await page.waitForTimeout(600);
  await page.getByRole("button", { name: "Start both" }).click();
  await page.getByTestId("compare-summary").waitFor({ timeout: RUN_TIMEOUT_MS });
}

async function shot(page: Page, name: string): Promise<void> {
  await page.screenshot({ path: `${OUT}${name}.png`, fullPage: true });
}

/** The recorded walkthrough, at device scale 1, with a check screenshot of each page. */
async function record(browser: Browser): Promise<void> {
  const context: BrowserContext = await browser.newContext({
    viewport: VIEWPORT,
    deviceScaleFactor: 1,
    recordVideo: { dir: OUT, size: VIEWPORT },
  });
  const page = await context.newPage();

  await startRun(page, HARNESS, TASK);
  await page.waitForTimeout(1500);
  await shot(page, "run-1x");

  await page.getByRole("link", { name: "permalink" }).click();
  await page.waitForURL(/\/runs\//);
  await page.getByTestId("run-summary").waitFor();
  await page.waitForTimeout(1200);
  await shot(page, "permalink-1x");

  await compare(page);
  await page.waitForTimeout(1500);
  await shot(page, "compare-1x");

  await page.getByRole("link", { name: "Leaderboard" }).click();
  await page.getByTestId("leaderboard").waitFor();
  await page.waitForTimeout(1500);
  await shot(page, "leaderboard-1x");

  const video = page.video();
  await context.close();
  if (video) {
    await video.saveAs(`${OUT}demo.webm`);
    await video.delete();
  }
}

/** Stills for the README, at device scale 2. */
async function stills(browser: Browser): Promise<void> {
  const context = await browser.newContext({ viewport: VIEWPORT, deviceScaleFactor: 2 });
  const page = await context.newPage();
  await startRun(page, HARNESS, TASK);
  await shot(page, "run");
  await page.goto(`${WEB_URL}/leaderboard`);
  await page.getByTestId("leaderboard").waitFor();
  await shot(page, "leaderboard");
  await context.close();
}

async function main(): Promise<void> {
  await rm(`${OUT}demo.webm`, { force: true });
  await mkdir(OUT, { recursive: true });
  // PLAYWRIGHT_CHROMIUM_PATH points at a system Chromium when the bundled one is not installed.
  const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_PATH });
  try {
    await record(browser);
    await stills(browser);
  } finally {
    await browser.close();
  }
  console.log(`wrote demo.webm and screenshots to ${OUT}`);
}

main().catch((error: unknown) => {
  console.error(error);
  process.exitCode = 1;
});
