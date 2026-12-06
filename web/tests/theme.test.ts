import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { THEME_INIT_SCRIPT, THEME_STORAGE_KEY } from "@/lib/theme";

/** Run the <head> script against a stand-in document and storage. */
function runInitScript(stored: string | null | Error): Record<string, string> {
  const dataset: Record<string, string> = {};
  const localStorage = {
    getItem: (key: string) => {
      if (stored instanceof Error) throw stored;
      return key === THEME_STORAGE_KEY ? stored : null;
    },
  };
  const document = { documentElement: { dataset } };
  new Function("localStorage", "document", THEME_INIT_SCRIPT)(localStorage, document);
  return dataset;
}

describe("theme", () => {
  it("is dark unless light was chosen before", () => {
    expect(runInitScript(null).theme).toBeUndefined();
    expect(runInitScript("dark").theme).toBeUndefined();
    expect(runInitScript("light").theme).toBe("light");
  });

  it("stays dark when storage is blocked", () => {
    expect(runInitScript(new Error("blocked")).theme).toBeUndefined();
  });
});

describe("stylesheets", () => {
  const read = (path: string) =>
    readFileSync(fileURLToPath(new URL(path, import.meta.url)), "utf8");

  // The design system's one accent (violet: primary button, current nav item, focus ring) is the only hue allowed.
  const ACCENT = new Set(["#a78bfa", "#c4b5fd", "#6d28d9", "#5b21b6"]);

  it("use no colour with a hue but the accent", () => {
    for (const path of ["../app/globals.css", "../styles/ink.css"]) {
      const css = read(path);
      // oklch/hsl/rgb with a non-zero chroma or a named hue would show up here.
      expect(css, path).not.toMatch(/oklch\(|hsl\(|rgb\(/);
      for (const hex of css.match(/#[0-9a-f]{6}\b/gi) ?? []) {
        const [r, g, b] = [1, 3, 5].map((i) => hex.slice(i, i + 2).toLowerCase());
        expect(ACCENT.has(hex.toLowerCase()) || (r === g && g === b), `${path} ${hex}`).toBe(true);
      }
    }
  });

  it("take gaps only from the spacing scale", () => {
    const css = read("../app/globals.css");
    for (const [, size] of css.matchAll(/--space-(\d+)/g)) {
      expect([4, 8, 12, 16, 24, 32, 40, 60, 88]).toContain(Number(size));
    }
  });
});
