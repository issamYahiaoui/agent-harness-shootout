import Link from "next/link";

export default function NotFound() {
  return (
    <div className="space-y-4 text-sm">
      <h1 className="text-3xl font-medium tracking-tight">Not found</h1>
      <p className="text-muted-foreground">The API has no run or page at this address.</p>
      <Link href="/" className="btn outline">
        Start a run
      </Link>
    </div>
  );
}
