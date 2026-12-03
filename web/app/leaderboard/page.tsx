import type { Metadata } from "next";
import { connection } from "next/server";

import { ApiUnavailable } from "@/components/api-unavailable";
import { DataTable } from "@/components/blocks/data-table";
import { PageHeader } from "@/components/page-header";
import { api } from "@/lib/api";
import { formatCount, formatMs, formatPercent } from "@/lib/format";
import type { Standing } from "@/lib/schemas";
import { settle } from "@/lib/settle";

export const metadata: Metadata = { title: "Leaderboard" };

const COLUMNS = [
  { label: "harness" },
  { label: "runs", numeric: true },
  { label: "passed", numeric: true },
  { label: "pass rate", numeric: true },
  { label: "p50", numeric: true },
  { label: "p95", numeric: true },
  { label: "tokens in (mean)", numeric: true },
  { label: "tokens out (mean)", numeric: true },
  { label: "steps (mean)", numeric: true },
];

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
    return <p className="muted">No finished runs yet.</p>;
  }
  const rows = standings.map((s) => ({
    key: s.harness,
    cells: [
      { text: s.harness },
      { text: formatCount(s.runs) },
      { text: formatCount(s.passed) },
      { text: formatPercent(s.pass_rate) },
      // Sort by milliseconds: "950 ms" and "1.20 s" do not compare as shown.
      { text: formatMs(s.p50_ms), sortValue: String(s.p50_ms ?? "") },
      { text: formatMs(s.p95_ms), sortValue: String(s.p95_ms ?? "") },
      { text: formatCount(s.mean_input_tokens, 1) },
      { text: formatCount(s.mean_output_tokens, 1) },
      { text: formatCount(s.mean_steps, 2) },
    ],
  }));
  return (
    <DataTable
      title="Standings by harness"
      testId="leaderboard"
      columns={COLUMNS}
      rows={rows}
      filter="Filter harnesses"
    />
  );
}
