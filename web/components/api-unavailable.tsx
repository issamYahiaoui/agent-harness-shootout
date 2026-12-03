import { CodeBlock } from "@/components/blocks/code-block";

export function ApiUnavailable({ message }: { message: string }) {
  return (
    <section role="alert" className="stack">
      <p className="state fail">The API did not answer.</p>
      <p className="meta">{message}</p>
      <CodeBlock title="Start it, then reload" lang="sh" source="uv run shootout serve --migrate" />
    </section>
  );
}
