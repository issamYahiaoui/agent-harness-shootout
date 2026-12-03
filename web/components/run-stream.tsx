"use client";

import { useEffect } from "react";

import { PassBadge } from "@/components/pass-badge";
import { RunSummary } from "@/components/run-summary";
import { StepList } from "@/components/step-list";
import type { RunView } from "@/lib/schemas";
import { useRunStream } from "./use-run-stream";

interface RunStreamProps {
  runId: string;
  title?: string;
  /** Called once with the stored run when the stream ends. */
  onFinished?: (run: RunView) => void;
}

/** A live run: steps appear as the harness calls tools, then the outcome. */
export function RunStream({ runId, title, onFinished }: RunStreamProps) {
  const state = useRunStream(runId);
  const { run } = state;

  useEffect(() => {
    if (run && run.status === "finished") onFinished?.(run);
  }, [run, onFinished]);

  const live = state.phase === "connecting" || state.phase === "streaming";
  return (
    <section
      className="card stack min-w-0"
      data-testid="run-stream"
      data-phase={state.phase}
      data-run-id={runId}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 className="font-mono text-base">{title ?? state.harness ?? "run"}</h2>
        {state.taskId && <span className="meta font-mono">{state.taskId}</span>}
        <span className="ml-auto">
          {live ? (
            <span className="state warn">
              {state.phase === "connecting" ? "connecting" : "running"}
            </span>
          ) : state.phase === "failed" ? (
            <span className="state fail">stream error</span>
          ) : (
            <PassBadge passed={state.passed} />
          )}
        </span>
      </div>
      <StepList steps={state.steps} pending={live} />
      {run && run.status === "finished" && <RunSummary run={run} />}
      {state.phase === "failed" && state.error && (
        <p role="alert" className="out error">
          {state.error}
        </p>
      )}
    </section>
  );
}
