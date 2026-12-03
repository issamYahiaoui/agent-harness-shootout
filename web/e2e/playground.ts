/**
 * Drives the playground like a first-time visitor: the default example must show a passing
 * result without any input, a preset must start from the keyboard, and an edited input must run.
 * Then the same page on a phone-sized screen.
 *
 * Runs against any deployment: WEB_URL (default http://localhost:3000). CI runs it against a
 * local stack, and the deploy job runs it against the live site after each release.
 */
import assert from "node:assert/strict";

import { chromium, devices, type Browser, type Page } from "playwright";

const WEB_URL = (process.env.WEB_URL ?? "http://localhost:3000").replace(/\/+$/, "");
const FIRST_RESULT_MS = 10_000;
const RUN_TIMEOUT_MS = 30_000;

async function finishedRun(page: Page, timeout = RUN_TIMEOUT_MS) {
  const stream = page.locator('[data-testid="run-stream"][data-phase="finished"]');
  await stream.getByTestId("run-summary").waitFor({ timeout });
  return stream;
}

async function expectPassed(page: Page, harness: string, task: string): Promise<void> {
  const stream = await finishedRun(page);
  const text = await stream.innerText();
  assert.match(text, new RegExp(harness), `the result is for ${harness}`);
  assert.match(text, new RegExp(task), `the result is for ${task}`);
  assert.equal(await stream.getByTestId("pass-badge").first().innerText(), "passed");
}

async function defaultExample(page: Page): Promise<void> {
  const opened = Date.now();
  await page.goto(`${WEB_URL}/`);
  await page.getByTestId("scripted-note").waitFor();
  await finishedRun(page, FIRST_RESULT_MS);
  console.log(`default example: result after ${Date.now() - opened} ms`);
  await expectPassed(page, "baseline", "calc-arithmetic");
}

async function presetByKeyboard(page: Page): Promise<void> {
  const preset = page.getByRole("button", { name: "Search, then calculate" });
  await preset.focus();
  const previous = await page.getByTestId("run-stream").getAttribute("data-run-id");
  await page.keyboard.press("Enter");
  await page.locator(`[data-testid="run-stream"]:not([data-run-id="${previous}"])`).waitFor();
  await expectPassed(page, "langgraph", "search-calc-capacity");
  assert.equal(await preset.getAttribute("aria-pressed"), "true");
  console.log("preset from the keyboard: passed");
}

async function editedInput(page: Page): Promise<void> {
  await page.getByLabel("Harness").selectOption("openai-agents");
  await page.getByLabel("Task").selectOption("fetch-order-status");
  const previous = await page.getByTestId("run-stream").getAttribute("data-run-id");
  await page.getByRole("button", { name: "Start run" }).click();
  await page.locator(`[data-testid="run-stream"]:not([data-run-id="${previous}"])`).waitFor();
  await expectPassed(page, "openai-agents", "fetch-order-status");
  console.log("edited input: passed");
}

async function onAPhone(browser: Browser): Promise<void> {
  const context = await browser.newContext({ ...devices["Pixel 7"], colorScheme: "dark" });
  const page = await context.newPage();
  await page.goto(`${WEB_URL}/`);
  await finishedRun(page, FIRST_RESULT_MS);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  assert.ok(overflow <= 0, `no horizontal scroll on a phone (overflow ${overflow}px)`);
  await context.close();
  console.log("phone, dark theme: result shown, no horizontal scroll");
}

async function main(): Promise<void> {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await defaultExample(page);
    await presetByKeyboard(page);
    await editedInput(page);
    await onAPhone(browser);
  } finally {
    await browser.close();
  }
  console.log(`playground OK at ${WEB_URL}`);
}

await main();
