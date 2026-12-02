"use client";

import { useState, useTransition } from "react";

import { RunStream } from "@/components/run-stream";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { api } from "@/lib/api";
import type { Task } from "@/lib/schemas";

/** Pick a harness and a task, start the run, then watch it stream. */
export function RunLauncher({ harnesses, tasks }: { harnesses: string[]; tasks: Task[] }) {
  const [harness, setHarness] = useState(harnesses[0] ?? "");
  const [taskId, setTaskId] = useState(tasks[0]?.id ?? "");
  const [runId, setRunId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, startTransition] = useTransition();
  const task = tasks.find((candidate) => candidate.id === taskId);

  function start() {
    setError(null);
    startTransition(async () => {
      try {
        const run = await api.startRun({ harness, task_id: taskId });
        setRunId(run.id);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : String(cause));
      }
    });
  }

  return (
    <div className="space-y-4">
      <form
        className="grid gap-3 sm:grid-cols-[12rem_1fr_auto] sm:items-end"
        onSubmit={(event) => {
          event.preventDefault();
          start();
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="harness">Harness</Label>
          <NativeSelect id="harness" value={harness} onChange={(e) => setHarness(e.target.value)}>
            {harnesses.map((name) => (
              <NativeSelectOption key={name} value={name}>
                {name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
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
        <Button type="submit" disabled={starting || !harness || !taskId}>
          {starting ? "Starting…" : "Start run"}
        </Button>
      </form>
      {task && <TaskDetails task={task} />}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {runId && <RunStream key={runId} runId={runId} />}
    </div>
  );
}

export function TaskDetails({ task }: { task: Task }) {
  return (
    <div className="rounded-md border px-3 py-2 text-sm">
      <p>{task.prompt}</p>
      <p className="mt-1 text-xs text-muted-foreground">
        checker <span className="font-mono">{task.checker}</span> · expected tools{" "}
        <span className="font-mono">{task.expected_tools.join(", ") || "none"}</span>
      </p>
    </div>
  );
}
