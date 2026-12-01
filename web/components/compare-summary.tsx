import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { compareRuns, type CompareRow } from "@/lib/compare";
import { formatCount, formatSigned } from "@/lib/format";
import type { RunView } from "@/lib/schemas";
import { cn } from "@/lib/utils";

/** The two runs' numbers in one table, with b minus a. Lower is better except for "passed". */
export function CompareSummary({ a, b }: { a: RunView; b: RunView }) {
  const rows = compareRuns(a, b);
  return (
    <div className="rounded-md border" data-testid="compare-summary">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>metric</TableHead>
            <TableHead className="text-right font-mono">{a.harness}</TableHead>
            <TableHead className="text-right font-mono">{b.harness}</TableHead>
            <TableHead className="text-right">difference</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.metric}>
              <TableCell>{row.metric}</TableCell>
              <ValueCell row={row} side="a" />
              <ValueCell row={row} side="b" />
              <TableCell className="text-right text-muted-foreground tabular-nums">
                {row.delta === null ? "–" : formatSigned(row.delta)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function ValueCell({ row, side }: { row: CompareRow; side: "a" | "b" }) {
  const value = row[side];
  const text =
    value === null ? "–" : typeof value === "boolean" ? (value ? "yes" : "no") : formatCount(value);
  return (
    <TableCell
      className={cn("text-right tabular-nums", row.better === side && "font-semibold text-primary")}
    >
      {text}
    </TableCell>
  );
}
