"use client";

import { useEffect, useRef, useState, useTransition } from "react";

import { RunStream } from "@/components/run-stream";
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
    <div className="grid gap-6">
      {presets.length > 0 && (
        <div className="chips items-center" role="group" aria-label="Examples">
          <span className="label me-1">Examples</span>
          {presets.map((preset) => (
            <button
              key={preset.label}
              type="button"
              className="chip disabled:cursor-not-allowed disabled:opacity-45"
              aria-pressed={preset === activePreset}
              disabled={starting}
              onClick={() => choose(preset)}
            >
              {preset.label}
            </button>
          ))}
        </div>
      )}
      <div className="stack">
        <form
          className="controls sm:grid-cols-[12rem_minmax(0,1fr)_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            start(harness, taskId);
          }}
        >
          <Choice id="harness" label="Harness" value={harness} onChange={setHarness}>
            {harnesses}
          </Choice>
          <Choice id="task" label="Task" value={taskId} onChange={setTaskId}>
            {tasks.map((t) => t.id)}
          </Choice>
          <button className="btn" type="submit" disabled={starting || !harness || !taskId}>
            {starting ? "Starting…" : "Start run"}
          </button>
        </form>
        {task && <TaskDetails task={task} />}
      </div>
      {error && (
        <p role="alert" className="out error">
          {error}
        </p>
      )}
      {runId && <RunStream key={runId} runId={runId} />}
    </div>
  );
}

/** A labelled select over plain string options. */
export function Choice({
  id,
  label,
  value,
  onChange,
  children,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  children: string[];
}) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <select id={id} className="select" value={value} onChange={(e) => onChange(e.target.value)}>
        {children.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </div>
  );
}

export function TaskDetails({ task }: { task: Task }) {
  return (
    <div className="note grid gap-1">
      <p className="text-foreground">{task.prompt}</p>
      <p className="meta">
        checker <code>{task.checker}</code> · expected tools{" "}
        <code>{task.expected_tools.join(", ") || "none"}</code>
      </p>
    </div>
  );
}
