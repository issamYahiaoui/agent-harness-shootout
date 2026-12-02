import type { Metadata } from "next";
import { connection } from "next/server";

import { ApiUnavailable } from "@/components/api-unavailable";
import { CompareLauncher } from "@/components/compare-launcher";
import { PageHeader } from "@/components/page-header";
import { api } from "@/lib/api";
import { settle } from "@/lib/settle";

export const metadata: Metadata = { title: "Compare" };

export default async function ComparePage() {
  await connection();
  const lists = await settle(Promise.all([api.listHarnesses(), api.listTasks()]));
  return (
    <>
      <PageHeader title="Compare">
        One task, two harnesses, started together. The table appears when both runs finish.
      </PageHeader>
      {lists.ok ? (
        <CompareLauncher harnesses={lists.value[0]} tasks={lists.value[1]} />
      ) : (
        <ApiUnavailable message={lists.error} />
      )}
    </>
  );
}
