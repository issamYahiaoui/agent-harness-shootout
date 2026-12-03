import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { runInNewContext } from "node:vm";

import { describe, expect, it } from "vitest";

import { compareCells, highlight, type Ink } from "@/lib/ink";

/** The vendored script, run the way it runs without a document: it exports its pure functions. */
function vendoredInk(): Ink {
  const source = readFileSync(fileURLToPath(new URL("../public/ink.js", import.meta.url)), "utf8");
  const sandbox = { module: { exports: {} as Ink } };
  runInNewContext(source, sandbox);
  return sandbox.module.exports;
}

describe("ink", () => {
  const ink = vendoredInk();

  it("highlights with the script's tokens, which join back to the source", () => {
    const source = '{"tool": "calculator", "ok": true}';
    const tokens = highlight(source, "json", ink);
    expect(tokens.map(([, text]) => text).join("")).toBe(source);
    expect(tokens).toContainEqual(["key", '"tool"']);
    expect(tokens).toContainEqual(["text", '"calculator"']);
    expect(tokens).toContainEqual(["word", "true"]);
  });

  it("shows plain text when the script is missing", () => {
    expect(highlight("uv run shootout", "sh", undefined)).toEqual([["", "uv run shootout"]]);
  });

  it("sorts numbers by value and puts empty cells last", () => {
    const cells = ["1,200", "", "95", "310"];
    expect(cells.sort((a, b) => compareCells(a, b, false, ink))).toEqual([
      "95",
      "310",
      "1,200",
      "",
    ]);
    expect(compareCells("b", "a", true, ink)).toBeLessThan(0);
  });

  it("falls back to a numeric-aware order without the script", () => {
    expect(["10", "9", "a"].sort((a, b) => compareCells(a, b, false, undefined))).toEqual([
      "9",
      "10",
      "a",
    ]);
  });
});
