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
      <PageHeader title="Run">
        Pick a harness and a task. Each tool call appears as the harness makes it.
      </PageHeader>
      {lists.ok ? (
        <RunLauncher harnesses={lists.value[0]} tasks={lists.value[1]} />
      ) : (
        <ApiUnavailable message={lists.error} />
      )}
    </>
  );
}
