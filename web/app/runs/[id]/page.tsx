import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { connection } from "next/server";

import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { PassBadge } from "@/components/pass-badge";
import { RunStream } from "@/components/run-stream";
import { RunSummary } from "@/components/run-summary";
import { StepList } from "@/components/step-list";
import { api } from "@/lib/api";
import { fromRun } from "@/lib/run-state";
import { settle } from "@/lib/settle";

interface Props {
  params: Promise<{ id: string }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  return { title: `Run ${id.slice(0, 8)}` };
}

export default async function RunPermalinkPage({ params }: Props) {
  await connection();
  const { id } = await params;
  const result = await settle(api.getRun(id));
  if (!result.ok) return <ApiUnavailable message={result.error} />;
  const run = result.value;
  if (run === null) notFound();

  if (run.status === "running") {
    return (
      <>
        <PageHeader title={`Run ${run.id}`}>Still running; following its events.</PageHeader>
        <RunStream runId={run.id} />
      </>
    );
  }

  const { steps } = fromRun(run);
  return (
    <>
      <PageHeader title={`Run ${run.id}`}>
        Started {run.created_at.replace("T", " ").slice(0, 19)} UTC
      </PageHeader>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-mono font-semibold">{run.harness}</span>
          <span className="font-mono text-muted-foreground">{run.task_id}</span>
          <PassBadge passed={run.passed} />
        </div>
        <StepList steps={steps} />
        <RunSummary run={run} showPermalink={false} />
      </div>
    </>
  );
}
