import Link from "next/link";

import { PassBadge } from "@/components/pass-badge";
import { describeStopReason, formatCount, formatMs } from "@/lib/format";
import type { RunView } from "@/lib/schemas";

/** Outcome of a finished run: answer, stop reason, pass/fail, tokens and time. */
export function RunSummary({
  run,
  showPermalink = true,
}: {
  run: RunView;
  showPermalink?: boolean;
}) {
  const trajectory = run.trajectory;
  return (
    <section className="stack" data-testid="run-summary">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
        <PassBadge passed={run.passed} />
        {trajectory && (
          <span className="meta">stop: {describeStopReason(trajectory.stop_reason)}</span>
        )}
        {showPermalink && (
          <Link href={`/runs/${run.id}`} className="ml-auto text-sm">
            Permalink
          </Link>
        )}
      </div>
      {trajectory && (
        <>
          <div className="field">
            <span className="label">Final answer</span>
            <p className="note break-words whitespace-pre-wrap">
              {trajectory.final_answer || "(empty)"}
            </p>
          </div>
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Stat label="tokens in" value={formatCount(trajectory.usage.input_tokens)} />
            <Stat label="tokens out" value={formatCount(trajectory.usage.output_tokens)} />
            <Stat label="steps" value={formatCount(trajectory.steps.length)} />
            <Stat label="duration" value={formatMs(trajectory.duration_ms)} />
          </dl>
          <p className="meta">model {trajectory.model}</p>
        </>
      )}
      {run.error && <p className="out error">error: {run.error}</p>}
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid gap-1">
      <dt className="meta">{label}</dt>
      <dd className="m-0 font-medium tabular-nums">{value}</dd>
    </div>
  );
}
