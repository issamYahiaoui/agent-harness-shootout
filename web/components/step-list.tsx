import { JsonBlock } from "@/components/blocks/json-block";
import { formatMs } from "@/lib/format";
import type { StepEvent } from "@/lib/schemas";

/** What a step sent and got back, as one JSON value. */
export function stepValue(step: StepEvent): Record<string, unknown> {
  return step.error === null
    ? { arguments: step.arguments, result: step.result }
    : { arguments: step.arguments, error: step.error };
}

/** The tool calls of a run, one block each. Renders on the server or the client. */
export function StepList({ steps, pending = false }: { steps: StepEvent[]; pending?: boolean }) {
  if (steps.length === 0 && !pending) {
    return <p className="muted">No tool calls.</p>;
  }
  return (
    <ol className="stack list-none p-0" data-testid="step-list">
      {steps.map((step) => (
        <li key={step.index}>
          <JsonBlock
            title={`${step.index + 1} ${step.name} · ${formatMs(step.duration_ms)}`}
            value={stepValue(step)}
          />
        </li>
      ))}
      {pending && (
        <li className="meta" aria-live="polite">
          Waiting for the next tool call…
        </li>
      )}
    </ol>
  );
}
