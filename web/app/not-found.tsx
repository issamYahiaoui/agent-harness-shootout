import Link from "next/link";

export default function NotFound() {
  return (
    <div className="space-y-2 text-sm">
      <h1 className="text-xl font-semibold">Not found</h1>
      <p className="text-muted-foreground">The API has no run or page at this address.</p>
      <Link href="/" className="text-primary underline-offset-4 hover:underline">
        Start a run
      </Link>
    </div>
  );
}
