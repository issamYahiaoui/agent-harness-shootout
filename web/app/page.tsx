import { connection } from "next/server";

import { ApiUnavailable } from "@/components/api-unavailable";
import { PageHeader } from "@/components/page-header";
import { RunLauncher } from "@/components/run-launcher";
import { api } from "@/lib/api";
import { settle } from "@/lib/settle";

export default async function RunPage() {
  await connection();
  const lists = await settle(Promise.all([api.listHarnesses(), api.listTasks()]));
  return (
    <>
      <PageHeader title="Playground">
        Pick an example, or a harness and a task. Each tool call appears as the harness makes it.
      </PageHeader>
      <p
        data-testid="scripted-note"
        className="mb-5 rounded-md border border-dashed px-3 py-2 text-sm text-muted-foreground"
      >
        Runs go through the project&apos;s real API, harnesses and tools. The model is a scripted
        fake that replays a fixed plan per task, not a live LLM: no tokens are spent and no key is
        needed. Runs are stored for the leaderboard; your address is kept only as a hash, for an
        hour, to rate-limit runs.
      </p>
      {lists.ok ? (
        <RunLauncher harnesses={lists.value[0]} tasks={lists.value[1]} />
      ) : (
        <ApiUnavailable message={lists.error} />
      )}
    </>
  );
}
