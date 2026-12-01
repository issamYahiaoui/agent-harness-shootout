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
    <div className="space-y-3 rounded-md border bg-muted/40 p-3 text-sm" data-testid="run-summary">
      <div className="flex flex-wrap items-center gap-2">
        <PassBadge passed={run.passed} />
        {trajectory && (
          <span className="text-muted-foreground">
            stop: {describeStopReason(trajectory.stop_reason)}
          </span>
        )}
        {showPermalink && (
          <Link
            href={`/runs/${run.id}`}
            className="ml-auto text-primary underline-offset-4 hover:underline"
          >
            permalink
          </Link>
        )}
      </div>
      {trajectory && (
        <>
          <div>
            <div className="text-xs text-muted-foreground">final answer</div>
            <div className="font-mono break-words whitespace-pre-wrap">
              {trajectory.final_answer || "(empty)"}
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1 sm:grid-cols-4">
            <Stat label="tokens in" value={formatCount(trajectory.usage.input_tokens)} />
            <Stat label="tokens out" value={formatCount(trajectory.usage.output_tokens)} />
            <Stat label="steps" value={formatCount(trajectory.steps.length)} />
            <Stat label="duration" value={formatMs(trajectory.duration_ms)} />
          </dl>
          <div className="text-xs text-muted-foreground">model {trajectory.model}</div>
        </>
      )}
      {run.error && <p className="font-mono text-xs text-destructive">error: {run.error}</p>}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  );
}
