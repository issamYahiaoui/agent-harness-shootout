"use client";

import { useCallback, useState, useTransition } from "react";

import { CompareSummary } from "@/components/compare-summary";
import { TaskDetails } from "@/components/run-launcher";
import { RunStream } from "@/components/run-stream";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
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
    <div className="space-y-4">
      <form
        className="grid gap-3 sm:grid-cols-[1fr_10rem_10rem_auto] sm:items-end"
        onSubmit={(event) => {
          event.preventDefault();
          start();
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="task">Task</Label>
          <NativeSelect id="task" value={taskId} onChange={(e) => setTaskId(e.target.value)}>
            {tasks.map((t) => (
              <NativeSelectOption key={t.id} value={t.id}>
                {t.id}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
        <HarnessSelect
          id="harness-a"
          label="Harness A"
          value={harnessA}
          onChange={setHarnessA}
          options={harnesses}
        />
        <HarnessSelect
          id="harness-b"
          label="Harness B"
          value={harnessB}
          onChange={setHarnessB}
          options={harnesses}
        />
        <Button type="submit" disabled={starting || !taskId || !harnessA || !harnessB}>
          {starting ? "Starting…" : "Start both"}
        </Button>
      </form>
      {task && <TaskDetails task={task} />}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {finished.a && finished.b && <CompareSummary a={finished.a} b={finished.b} />}
      {runs && (
        <div className="grid gap-4 lg:grid-cols-2">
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

function HarnessSelect(props: {
  id: string;
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={props.id}>{props.label}</Label>
      <NativeSelect
        id={props.id}
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
      >
        {props.options.map((name) => (
          <NativeSelectOption key={name} value={name}>
            {name}
          </NativeSelectOption>
        ))}
      </NativeSelect>
    </div>
  );
}
