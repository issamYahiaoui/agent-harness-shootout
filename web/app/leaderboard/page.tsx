import type { Metadata } from "next";
import { connection } from "next/server";

import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { formatCount, formatMs, formatPercent } from "@/lib/format";
import type { Standing } from "@/lib/schemas";
import { settle } from "@/lib/settle";

export const metadata: Metadata = { title: "Leaderboard" };

const NUMERIC = "text-right tabular-nums";

export default async function LeaderboardPage() {
  await connection();
  const result = await settle(api.leaderboard());
  return (
    <>
      <PageHeader title="Leaderboard">
        Every finished run stored by the API, grouped by harness. Latency is wall time per run.
      </PageHeader>
      {result.ok ? (
        <Standings standings={result.value} />
      ) : (
        <ApiUnavailable message={result.error} />
      )}
    </>
  );
}

function Standings({ standings }: { standings: Standing[] }) {
  if (standings.length === 0) {
    return <p className="text-sm text-muted-foreground">No finished runs yet.</p>;
  }
  return (
    <div className="rounded-md border" data-testid="leaderboard">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>harness</TableHead>
            <TableHead className="text-right">runs</TableHead>
            <TableHead className="text-right">passed</TableHead>
            <TableHead className="text-right">pass rate</TableHead>
            <TableHead className="text-right">p50</TableHead>
            <TableHead className="text-right">p95</TableHead>
            <TableHead className="text-right">tokens in (mean)</TableHead>
            <TableHead className="text-right">tokens out (mean)</TableHead>
            <TableHead className="text-right">steps (mean)</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {standings.map((s) => (
            <TableRow key={s.harness}>
              <TableCell className="font-mono font-medium">{s.harness}</TableCell>
              <TableCell className={NUMERIC}>{formatCount(s.runs)}</TableCell>
              <TableCell className={NUMERIC}>{formatCount(s.passed)}</TableCell>
              <TableCell className={NUMERIC}>
                <PassRate rate={s.pass_rate} />
              </TableCell>
              <TableCell className={NUMERIC}>{formatMs(s.p50_ms)}</TableCell>
              <TableCell className={NUMERIC}>{formatMs(s.p95_ms)}</TableCell>
              <TableCell className={NUMERIC}>{formatCount(s.mean_input_tokens, 1)}</TableCell>
              <TableCell className={NUMERIC}>{formatCount(s.mean_output_tokens, 1)}</TableCell>
              <TableCell className={NUMERIC}>{formatCount(s.mean_steps, 2)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function PassRate({ rate }: { rate: number }) {
  return (
    <span className="inline-flex items-center justify-end gap-2">
      <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-muted sm:inline-block">
        <span className="block h-full bg-primary" style={{ width: `${rate * 100}%` }} />
      </span>
      {formatPercent(rate)}
    </span>
  );
}
