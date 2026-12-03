export function ApiUnavailable({ message }: { message: string }) {
  return (
    <div role="alert" className="rounded-lg border border-dashed border-foreground p-4 text-sm">
      <p className="font-medium">The API did not answer.</p>
      <p className="mt-1 font-mono text-xs text-muted-foreground">{message}</p>
      <p className="mt-2 text-muted-foreground">
        Start it with <code className="font-mono">uv run shootout serve --migrate</code> and reload.
      </p>
    </div>
  );
}
