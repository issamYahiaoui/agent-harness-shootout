import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CodeBlock } from "@/components/blocks/code-block";
import { DataTable, filterRows, sortRows, type Row } from "@/components/blocks/data-table";
import { describeSize, JsonBlock } from "@/components/blocks/json-block";
import { stepValue } from "@/components/step-list";

const ROWS: Row[] = [
  { key: "baseline", cells: [{ text: "baseline" }, { text: "1.20 s", sortValue: "1200" }] },
  { key: "langgraph", cells: [{ text: "langgraph" }, { text: "950 ms", sortValue: "950" }] },
  { key: "pydantic-ai", cells: [{ text: "pydantic-ai" }, { text: "–", sortValue: "" }] },
];

describe("JSON block", () => {
  it("renders a folding tree, open two levels deep", () => {
    const html = renderToStaticMarkup(
      <JsonBlock title="step" value={{ arguments: { query: { deep: 1 } }, result: [1, "a"] }} />,
    );
    expect(html).toContain('<figure class="block">');
    expect(html).toContain('<div class="tree" role="group" aria-label="JSON" tabindex="0">');
    expect(html).toContain('<span class="t-key">arguments</span>');
    expect(html).toContain('<span class="t-text">&quot;a&quot;</span>');
    // root and "arguments" are open; "query" (third level) starts folded.
    expect(html.match(/<details open="">/g)).toHaveLength(3);
    expect(html).toContain('<button type="button" class="copy" aria-live="polite">Copy</button>');
  });

  it("names what a folded value holds", () => {
    expect(describeSize(1, false)).toBe("{ 1 key }");
    expect(describeSize(3, true)).toBe("[ 3 items ]");
  });

  it("shows a step's error in place of its result", () => {
    const base = { index: 0, name: "fetch", arguments: { url: "/x" }, duration_ms: 3 };
    expect(stepValue({ ...base, result: "ok", error: null })).toEqual({
      arguments: { url: "/x" },
      result: "ok",
    });
    expect(stepValue({ ...base, result: null, error: "404" })).toEqual({
      arguments: { url: "/x" },
      error: "404",
    });
  });
});

describe("code block", () => {
  it("renders plain text on the server, with a caption and copy", () => {
    const html = renderToStaticMarkup(<CodeBlock title="sh" lang="sh" source="make test" />);
    expect(html).toContain("<figcaption><span>sh</span>");
    expect(html).toContain("<pre><code>make test</code></pre>");
  });
});

describe("data table", () => {
  it("sorts by the sort value, both ways, with empty cells last", () => {
    const keys = (rows: Row[]) => rows.map((row) => row.key);
    expect(keys(sortRows(ROWS, { column: 1, down: false }))).toEqual([
      "langgraph",
      "baseline",
      "pydantic-ai",
    ]);
    expect(keys(sortRows(ROWS, { column: 0, down: true }))).toEqual([
      "pydantic-ai",
      "langgraph",
      "baseline",
    ]);
    expect(sortRows(ROWS, null)).toBe(ROWS);
  });

  it("filters rows by any cell, ignoring case", () => {
    expect(filterRows(ROWS, "GRAPH").map((row) => row.key)).toEqual(["langgraph"]);
    expect(filterRows(ROWS, "  ")).toBe(ROWS);
  });

  it("renders the shared table markup with sortable headers", () => {
    const html = renderToStaticMarkup(
      <DataTable
        title="Standings"
        columns={[{ label: "harness" }, { label: "p50", numeric: true }]}
        rows={ROWS}
        filter="Filter harnesses"
      />,
    );
    expect(html).toContain('<table class="data">');
    expect(html).toContain('<th class="num"><button type="button" class="sort">p50</button></th>');
    expect(html).toContain('<td class="num">950 ms</td>');
    expect(html).toContain('placeholder="Filter harnesses"');
  });
});
