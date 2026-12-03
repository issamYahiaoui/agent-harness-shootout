"use client";

import { useEffect, useRef, useState, useTransition } from "react";

import { RunStream } from "@/components/run-stream";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { api } from "@/lib/api";
import { availablePresets, playgroundRun, startErrorMessage, type Preset } from "@/lib/presets";
import type { Task } from "@/lib/schemas";

/** Pick a preset, or a harness and a task, start the run, then watch it stream. The first
 * preset starts as soon as the page opens, so a visitor sees a result without doing anything. */
export function RunLauncher({ harnesses, tasks }: { harnesses: string[]; tasks: Task[] }) {
  const presets = availablePresets(
    harnesses,
    tasks.map((t) => t.id),
  );
  const first = presets[0];
  const [harness, setHarness] = useState(first?.harness ?? harnesses[0] ?? "");
  const [taskId, setTaskId] = useState(first?.taskId ?? tasks[0]?.id ?? "");
  const [runId, setRunId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, startTransition] = useTransition();
  const autoStarted = useRef(false);
  const task = tasks.find((candidate) => candidate.id === taskId);

  function start(runHarness: string, runTaskId: string) {
    startTransition(async () => {
      setError(null);
      try {
        const run = await api.startRun(playgroundRun(runHarness, runTaskId));
        setRunId(run.id);
      } catch (cause) {
        setError(startErrorMessage(cause));
      }
    });
  }

  function choose(preset: Preset) {
    setHarness(preset.harness);
    setTaskId(preset.taskId);
    start(preset.harness, preset.taskId);
  }

  useEffect(() => {
    if (autoStarted.current || !first) return;
    autoStarted.current = true;
    start(first.harness, first.taskId);
  }, [first]);

  const activePreset = presets.find((p) => p.harness === harness && p.taskId === taskId);
  return (
    <div className="space-y-4">
      {presets.length > 0 && (
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Examples">
          <span className="text-sm text-muted-foreground">Examples</span>
          {presets.map((preset) => (
            <Button
              key={preset.label}
              type="button"
              size="sm"
              variant={preset === activePreset ? "secondary" : "outline"}
              aria-pressed={preset === activePreset}
              disabled={starting}
              onClick={() => choose(preset)}
            >
              {preset.label}
            </Button>
          ))}
        </div>
      )}
      <form
        className="grid gap-3 sm:grid-cols-[12rem_1fr_auto] sm:items-end"
        onSubmit={(event) => {
          event.preventDefault();
          start(harness, taskId);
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
