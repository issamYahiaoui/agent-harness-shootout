import Link from "next/link";

import { PageHeader } from "@/components/page-header";

export default function NotFound() {
  return (
    <>
      <PageHeader title="Not found">The API has no run or page at this address.</PageHeader>
      <Link href="/" className="btn outline">
        Start a run
      </Link>
    </>
  );
}
