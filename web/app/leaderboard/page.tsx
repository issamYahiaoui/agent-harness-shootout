import type { Metadata } from "next";
import { connection } from "next/server";

import { ApiUnavailable } from "@/components/api-unavailable";
import { DataTable, type Row } from "@/components/blocks/data-table";
import { PageHeader } from "@/components/page-header";
import { api } from "@/lib/api";
import { formatCount, formatMs, formatPercent } from "@/lib/format";
import { LEADERBOARD_VIEWS, type LeaderboardView, leaderboardView } from "@/lib/leaderboard";
import type { Standing, TaskStanding } from "@/lib/schemas";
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

const TASK_COLUMNS = [
  { label: "task" },
  { label: "harness" },
  { label: "runs", numeric: true },
  { label: "pass rate", numeric: true },
  { label: "p50", numeric: true },
  { label: "p95", numeric: true },
  { label: "steps (mean)", numeric: true },
];

export default async function LeaderboardPage({
  searchParams,
}: {
  searchParams: Promise<{ by?: string | string[] }>;
}) {
  await connection();
  const view = leaderboardView((await searchParams).by);
  return (
    <>
      <PageHeader title="Leaderboard">
        Every finished run stored by the API, grouped by harness or by task and harness. Latency is
        wall time per run.
      </PageHeader>
      <ViewSwitch current={view} />
      {view === "task" ? <ByTask /> : <ByHarness />}
    </>
  );
}

/** A plain GET form, so the switch works before the page's script has loaded. */
function ViewSwitch({ current }: { current: LeaderboardView }) {
  return (
    <form className="chips view-switch" method="get" aria-label="Group the leaderboard">
      {LEADERBOARD_VIEWS.map(({ by, label }) => (
        <button
          key={by}
          className="chip"
          type="submit"
          name="by"
          value={by}
          aria-pressed={by === current}
        >
          {label}
        </button>
      ))}
    </form>
  );
}

async function ByHarness() {
  const result = await settle(api.leaderboard());
  if (!result.ok) return <ApiUnavailable message={result.error} />;
  if (result.value.length === 0) return <NoRuns />;
  return (
    <DataTable
      title="Standings by harness"
      testId="leaderboard"
      columns={COLUMNS}
      rows={result.value.map(harnessRow)}
      filter="Filter harnesses"
    />
  );
}

async function ByTask() {
  const result = await settle(api.leaderboardByTask());
  if (!result.ok) return <ApiUnavailable message={result.error} />;
  if (result.value.length === 0) return <NoRuns />;
  return (
    <DataTable
      title="Standings by task"
      testId="leaderboard-by-task"
      columns={TASK_COLUMNS}
      rows={result.value.map(taskRow)}
      filter="Filter tasks and harnesses"
    />
  );
}

function NoRuns() {
  return <p className="muted">No finished runs yet.</p>;
}

// Sort latency by milliseconds: "950 ms" and "1.20 s" do not compare as shown.
const latency = (ms: number) => ({ text: formatMs(ms), sortValue: String(ms) });

function harnessRow(s: Standing): Row {
  return {
    key: s.harness,
    cells: [
      { text: s.harness },
      { text: formatCount(s.runs) },
      { text: formatCount(s.passed) },
      { text: formatPercent(s.pass_rate) },
      latency(s.p50_ms),
      latency(s.p95_ms),
      { text: formatCount(s.mean_input_tokens, 1) },
      { text: formatCount(s.mean_output_tokens, 1) },
      { text: formatCount(s.mean_steps, 2) },
    ],
  };
}

function taskRow(s: TaskStanding): Row {
  return {
    key: `${s.task_id}/${s.harness}`,
    cells: [
      { text: s.task_id },
      { text: s.harness },
      { text: formatCount(s.runs) },
      { text: formatPercent(s.pass_rate) },
      latency(s.p50_ms),
      latency(s.p95_ms),
      { text: formatCount(s.mean_steps, 2) },
    ],
  };
}
