"use client";

import { useCallback, useState, useTransition } from "react";

import { CompareSummary } from "@/components/compare-summary";
import { Choice, TaskDetails } from "@/components/run-launcher";
import { RunStream } from "@/components/run-stream";
import { api } from "@/lib/api";
import { playgroundRun } from "@/lib/presets";
import type { RunView, Task } from "@/lib/schemas";

interface Started {
  id: string;
  harness: string;
}

interface Pair {
  a: Started;
  b: Started;
}

/** One task, two harnesses, both started at once and streamed side by side. */
export function CompareLauncher({ harnesses, tasks }: { harnesses: string[]; tasks: Task[] }) {
  const [taskId, setTaskId] = useState(tasks[0]?.id ?? "");
  const [harnessA, setHarnessA] = useState(harnesses[0] ?? "");
  const [harnessB, setHarnessB] = useState(harnesses[1] ?? harnesses[0] ?? "");
  const [runs, setRuns] = useState<Pair | null>(null);
  const [finished, setFinished] = useState<{ a?: RunView; b?: RunView }>({});
  const [error, setError] = useState<string | null>(null);
  const [starting, startTransition] = useTransition();
  const task = tasks.find((candidate) => candidate.id === taskId);

  const onFinishedA = useCallback((run: RunView) => setFinished((f) => ({ ...f, a: run })), []);
  const onFinishedB = useCallback((run: RunView) => setFinished((f) => ({ ...f, b: run })), []);

  function start() {
    setError(null);
    setFinished({});
    startTransition(async () => {
      try {
        const [a, b] = await Promise.all([
          api.startRun(playgroundRun(harnessA, taskId)),
          api.startRun(playgroundRun(harnessB, taskId)),
        ]);
        setRuns({ a: { id: a.id, harness: a.harness }, b: { id: b.id, harness: b.harness } });
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : String(cause));
      }
    });
  }

  return (
    <div className="grid gap-6">
      <div className="stack">
        <form
          className="controls sm:grid-cols-[minmax(0,1fr)_10rem_10rem_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            start();
          }}
        >
          <Choice id="task" label="Task" value={taskId} onChange={setTaskId}>
            {tasks.map((t) => t.id)}
          </Choice>
          <Choice id="harness-a" label="Harness A" value={harnessA} onChange={setHarnessA}>
            {harnesses}
          </Choice>
          <Choice id="harness-b" label="Harness B" value={harnessB} onChange={setHarnessB}>
            {harnesses}
          </Choice>
          <button
            className="btn"
            type="submit"
            disabled={starting || !taskId || !harnessA || !harnessB}
          >
            {starting ? "Starting…" : "Start both"}
          </button>
        </form>
        {task && <TaskDetails task={task} />}
      </div>
      {error && (
        <p role="alert" className="out error">
          {error}
        </p>
      )}
      {finished.a && finished.b && <CompareSummary a={finished.a} b={finished.b} />}
      {runs && (
        <div className="grid gap-6 lg:grid-cols-2">
          <RunStream
            key={runs.a.id}
            runId={runs.a.id}
            title={`A · ${runs.a.harness}`}
            onFinished={onFinishedA}
          />
          <RunStream
            key={runs.b.id}
            runId={runs.b.id}
            title={`B · ${runs.b.harness}`}
            onFinished={onFinishedB}
          />
        </div>
      )}
    </div>
  );
}
