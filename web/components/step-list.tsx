import { formatJson, formatMs } from "@/lib/format";
import type { StepEvent } from "@/lib/schemas";
import { cn } from "@/lib/utils";

/** The tool calls of a run, one row each. Renders on the server or the client. */
export function StepList({ steps, pending = false }: { steps: StepEvent[]; pending?: boolean }) {
  if (steps.length === 0 && !pending) {
    return <p className="text-sm text-muted-foreground">No tool calls.</p>;
  }
  return (
    <ol className="divide-y rounded-md border text-sm" data-testid="step-list">
      {steps.map((step) => (
        <li key={step.index} className="grid grid-cols-[2rem_1fr_auto] gap-x-3 gap-y-1 px-3 py-2">
          <span className="text-muted-foreground tabular-nums">{step.index + 1}</span>
          <span className="font-mono font-medium">{step.name}</span>
          <span className="text-muted-foreground tabular-nums">{formatMs(step.duration_ms)}</span>
          <Field label="args" value={formatJson(step.arguments)} />
          {step.error === null ? (
            <Field label="result" value={formatJson(step.result)} />
          ) : (
            <Field label="error" value={step.error} className="text-destructive" />
          )}
        </li>
      ))}
      {pending && (
        <li className="px-3 py-2 text-muted-foreground" aria-live="polite">
          <span className="animate-pulse">waiting for the next tool call…</span>
        </li>
      )}
    </ol>
  );
}

function Field({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={cn("col-start-2 col-end-4 flex min-w-0 gap-2 font-mono text-xs", className)}>
      <span className="w-12 shrink-0 text-muted-foreground">{label}</span>
      <span className="min-w-0 break-words whitespace-pre-wrap">{value}</span>
    </div>
  );
}
