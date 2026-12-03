import { DataTable, type Cell } from "@/components/blocks/data-table";
import { compareRuns, type CompareRow } from "@/lib/compare";
import { formatCount, formatSigned } from "@/lib/format";
import type { RunView } from "@/lib/schemas";

/** The two runs' numbers in one table, with b minus a. Lower is better except for "passed". */
export function CompareSummary({ a, b }: { a: RunView; b: RunView }) {
  const rows = compareRuns(a, b).map((row) => ({
    key: row.metric,
    cells: [
      { text: row.metric },
      valueCell(row, "a"),
      valueCell(row, "b"),
      { text: row.delta === null ? "–" : formatSigned(row.delta), sortValue: deltaSort(row) },
    ],
  }));
  return (
    <DataTable
      title="Side by side · difference is B minus A, the better value in bold"
      testId="compare-summary"
      columns={[
        { label: "metric" },
        { label: a.harness, numeric: true },
        { label: b.harness, numeric: true },
        { label: "difference", numeric: true },
      ]}
      rows={rows}
    />
  );
}

function valueCell(row: CompareRow, side: "a" | "b"): Cell {
  const value = row[side];
  const text =
    value === null ? "–" : typeof value === "boolean" ? (value ? "yes" : "no") : formatCount(value);
  return { text, sortValue: value === null ? "" : undefined, strong: row.better === side };
}

function deltaSort(row: CompareRow): string {
  return row.delta === null ? "" : String(row.delta);
}
