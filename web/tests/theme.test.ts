import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { THEME_STORAGE_KEY, applyTheme, otherTheme, parseTheme } from "@/lib/theme";

class MemoryStorage implements Pick<Storage, "getItem" | "setItem"> {
  readonly items = new Map<string, string>();
  getItem(key: string): string | null {
    return this.items.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.items.set(key, value);
  }
}

function fakeRoot(): HTMLElement {
  return { dataset: {} } as unknown as HTMLElement;
}

describe("theme", () => {
  it("defaults to dark for anything but an explicit light", () => {
    expect(parseTheme(undefined)).toBe("dark");
    expect(parseTheme(null)).toBe("dark");
    expect(parseTheme("system")).toBe("dark");
    expect(parseTheme("light")).toBe("light");
  });

  it("flips between the two themes", () => {
    expect(otherTheme("dark")).toBe("light");
    expect(otherTheme("light")).toBe("dark");
  });

  it("sets data-theme for light, removes it for dark, and remembers the choice", () => {
    const root = fakeRoot();
    const storage = new MemoryStorage();
    applyTheme(root, "light", storage as unknown as Storage);
    expect(root.dataset.theme).toBe("light");
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe("light");
    applyTheme(root, "dark", storage as unknown as Storage);
    expect(root.dataset.theme).toBeUndefined();
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe("dark");
  });

  it("still switches when storage throws", () => {
    const root = fakeRoot();
    const storage = {
      setItem: () => {
        throw new Error("blocked");
      },
    } as unknown as Storage;
    expect(() => applyTheme(root, "light", storage)).not.toThrow();
    expect(root.dataset.theme).toBe("light");
  });
});

describe("stylesheets", () => {
  const read = (path: string) =>
    readFileSync(fileURLToPath(new URL(path, import.meta.url)), "utf8");

  it("use no colour with a hue", () => {
    for (const path of ["../app/globals.css", "../styles/ink.css"]) {
      const css = read(path);
      // oklch/hsl/rgb with a non-zero chroma or a named hue would show up here.
      expect(css, path).not.toMatch(/oklch\(|hsl\(|rgb\(/);
      for (const hex of css.match(/#[0-9a-f]{6}\b/gi) ?? []) {
        const [r, g, b] = [1, 3, 5].map((i) => hex.slice(i, i + 2).toLowerCase());
        expect(r === g && g === b, `${path} ${hex}`).toBe(true);
      }
    }
  });
});
