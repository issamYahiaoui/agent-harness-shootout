/**
 * Measures alignment and spacing on every page, at a phone, a tablet and a desktop width, in
 * both themes, and fails on any miss:
 *
 * - one left and one right edge: brand, section links (by their text), heading, intro and every
 *   top-level block start on the left edge; the theme icon (not its hit area) ends on the right;
 * - the heading sits 12px above its intro, and the content starts 24px below that;
 * - inside a block, the caption, code, tree and cells start 16px in, and "Copy" ends 16px in;
 * - header items share one centre line, and controls in a row share a height and a bottom line;
 * - no sideways scroll of the page.
 *
 * Runs against WEB_URL (default http://localhost:3000) with the API behind it, and prints the
 * measured edges and gaps.
 */
import assert from "node:assert/strict";

import { chromium, type Page } from "playwright";

const WEB_URL = (process.env.WEB_URL ?? "http://localhost:3000").replace(/\/+$/, "");
const WIDTHS = [375, 768, 1440];
const THEMES = ["dark", "light"] as const;
const TOLERANCE_PX = 1;

interface Measure {
  name: string;
  actual: number;
  expected: number;
}

/** Collected in the page: every number is a distance in CSS pixels. */
function measurePage(): Measure[] {
  const out: Measure[] = [];
  const box = (el: Element) => el.getBoundingClientRect();
  const textBox = (el: Element) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    return range.getBoundingClientRect();
  };
  const px = (el: Element, prop: string) =>
    Number.parseFloat(getComputedStyle(el).getPropertyValue(prop));
  const push = (name: string, actual: number, expected: number) =>
    out.push({ name, actual: Math.round(actual * 10) / 10, expected });

  const main = document.querySelector("main.wrap")!;
  const left = box(main).left + px(main, "padding-left");
  const right = box(main).right - px(main, "padding-right");
  const header = document.querySelector(".top .wrap")!;
  const headerRight = box(header).right - px(header, "padding-right");

  push("page overflow", document.documentElement.scrollWidth - innerWidth, 0);
  push("header right edge = content right edge", headerRight - right, 0);
  push("brand left", box(document.querySelector(".brand")!).left - left, 0);
  const firstSection = document.querySelector(".sections nav a");
  if (firstSection) push("section link text left", textBox(firstSection).left - left, 0);
  const theme = document.querySelector(".top .theme")!;
  const icon = box(theme).right - (box(theme).width - 20) / 2;
  push("theme icon right", icon - right, 0);

  const centre = (el: Element) => box(el).top + box(el).height / 2;
  const brandCentre = centre(document.querySelector(".brand")!);
  for (const el of document.querySelectorAll(".top .wrap:first-child nav a, .top .theme")) {
    push(`header centre: ${el.textContent || "theme"}`, centre(el) - brandCentre, 0);
  }

  const h1 = document.querySelector(".page-head h1")!;
  push("h1 left", box(h1).left - left, 0);
  const lead = document.querySelector(".page-head .lead");
  if (lead) {
    push("lead left", box(lead).left - left, 0);
    push("gap h1 → intro", box(lead).top - box(h1).bottom, 12);
  }
  const head = document.querySelector(".page-head")!;
  const next = head.nextElementSibling;
  if (next) push("gap intro → content", box(next).top - box(head).bottom, 24);

  // Top-level blocks: one left edge and one right edge.
  for (const el of main.querySelectorAll(":scope > *, :scope > * > *")) {
    const b = box(el);
    if (b.width === 0 || el.matches(".page-head > *, .btn, .chips > *")) continue;
    push(`left edge: ${el.tagName.toLowerCase()}.${el.className}`.slice(0, 70), b.left - left, 0);
    if (el.matches("figure, form, section, .note, .card, [data-testid]")) {
      push(
        `right edge: ${el.tagName.toLowerCase()}.${el.className}`.slice(0, 70),
        b.right - right,
        0,
      );
    }
  }

  // Inside a block: 16px in from the inner edge of the border, both sides.
  for (const block of [...document.querySelectorAll(".block")].slice(0, 3)) {
    const inner = box(block).left + block.clientLeft;
    const innerRight = box(block).right - block.clientLeft;
    const title = block.querySelector("figcaption > span");
    if (title) push("block caption in", textBox(title).left - inner, 16);
    const copy = block.querySelector(".copy");
    if (copy) push("block copy ends in", innerRight - textBox(copy).right, 16);
    const body = block.querySelector(".tree > *, pre code, td");
    if (body) {
      const start = body.matches("td") ? textBox(body).left : box(body).left;
      push(`block ${body.tagName.toLowerCase()} in`, start - inner, 16);
    }
  }

  // Controls in a row share a height and a bottom line.
  const controls = document.querySelector(".controls");
  if (controls && getComputedStyle(controls).gridTemplateColumns.split(" ").length > 1) {
    const items = [...controls.querySelectorAll(".select, .btn")];
    const first = box(items[0]!);
    for (const item of items.slice(1)) {
      push(`control height: ${item.id || item.textContent}`, box(item).height - first.height, 0);
      push(`control bottom: ${item.id || item.textContent}`, box(item).bottom - first.bottom, 0);
    }
  }
  return out;
}

async function settle(page: Page, path: string): Promise<void> {
  await page.goto(`${WEB_URL}${path}`);
  if (path === "/") {
    await page
      .locator('[data-testid="run-stream"][data-phase="finished"] [data-testid="run-summary"]')
      .waitFor({ timeout: 30_000 });
  }
  await page.evaluate(() => document.fonts.ready);
}

async function main(): Promise<void> {
  const browser = await chromium.launch();
  const misses: string[] = [];
  try {
    // A finished run gives the permalink page something to show.
    const first = await browser.newPage();
    await first.addInitScript({ content: "window.__name = (f) => f;" });
    await settle(first, "/");
    const permalink = await first.getByRole("link", { name: "Permalink" }).getAttribute("href");
    await first.close();
    const paths = [
      "/",
      "/compare",
      "/leaderboard",
      "/leaderboard?by=task",
      permalink ?? "/",
      "/no-such-page",
    ];

    for (const width of WIDTHS) {
      for (const theme of THEMES) {
        const context = await browser.newContext({ viewport: { width, height: 900 } });
        // tsx keeps function names with a helper that the page does not have.
        await context.addInitScript({ content: "window.__name = (f) => f;" });
        await context.addInitScript((t) => localStorage.setItem("theme", t), theme);
        const page = await context.newPage();
        for (const path of paths) {
          await settle(page, path);
          for (const m of await page.evaluate(measurePage)) {
            const ok = Math.abs(m.actual - m.expected) <= TOLERANCE_PX;
            const line = `${width}px ${theme} ${path} | ${m.name}: ${m.actual} (want ${m.expected})`;
            if (!ok) misses.push(line);
            if (theme === "dark" && (!ok || process.env.LAYOUT_VERBOSE)) console.log(line);
          }
        }
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
  assert.equal(misses.length, 0, `layout misses:\n${misses.join("\n")}`);
  console.log(`layout OK at ${WIDTHS.join(", ")}px in both themes`);
}

await main();
