"use client";

import { useEffect } from "react";

import { PassBadge } from "@/components/pass-badge";
import { RunSummary } from "@/components/run-summary";
import { StepList } from "@/components/step-list";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
    <Card data-testid="run-stream" data-phase={state.phase} data-run-id={runId}>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2 text-base">
          <span className="font-mono">{title ?? state.harness ?? "run"}</span>
          {state.taskId && (
            <span className="font-mono text-sm font-normal text-muted-foreground">
              {state.taskId}
            </span>
          )}
          <span className="ml-auto">
            {live ? (
              <Badge variant="outline" className="gap-1.5">
                <span className="size-1.5 animate-pulse rounded-full bg-primary" />
                {state.phase === "connecting" ? "connecting" : "running"}
              </Badge>
            ) : state.phase === "failed" ? (
              <Badge variant="destructive">stream error</Badge>
            ) : (
              <PassBadge passed={state.passed} />
            )}
          </span>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <StepList steps={state.steps} pending={live} />
        {run && run.status === "finished" && <RunSummary run={run} />}
        {state.phase === "failed" && state.error && (
          <p role="alert" className="font-mono text-xs text-destructive">
            {state.error}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
