import { CopyButton } from "@/components/blocks/copy-button";

/** Levels shown open when the tree first renders; deeper ones start folded. */
const OPEN_DEPTH = 2;

/** "3 keys", "1 item": what a folded object or array holds. */
export function describeSize(count: number, list: boolean): string {
  const noun = list ? "item" : "key";
  const size = `${count} ${noun}${count === 1 ? "" : "s"}`;
  return list ? `[ ${size} ]` : `{ ${size} }`;
}

/** A JSON value as a folding tree in a titled block, with a copy of the value as text. */
export function JsonBlock({
  title,
  value,
  testId,
}: {
  title: string;
  value: unknown;
  testId?: string;
}) {
  return (
    <figure className="block" data-testid={testId}>
      <figcaption>
        <span>{title}</span>
        <CopyButton text={JSON.stringify(value, null, 2) ?? "null"} />
      </figcaption>
      <div className="tree" role="group" aria-label="JSON" tabIndex={0}>
        <Branch value={value} depth={0} />
      </div>
    </figure>
  );
}

function Label({ name }: { name: string | number | undefined }) {
  if (name === undefined) return null;
  return (
    <>
      <span className={typeof name === "number" ? "meta" : "t-key"}>{String(name)}</span>
      {": "}
    </>
  );
}

function Branch({ value, name, depth }: { value: unknown; name?: string | number; depth: number }) {
  if (value === null || typeof value !== "object") {
    return (
      <div>
        <Label name={name} />
        <span className={typeof value === "string" ? "t-text" : undefined}>
          {JSON.stringify(value) ?? "null"}
        </span>
      </div>
    );
  }
  const list = Array.isArray(value);
  const entries: [string | number, unknown][] = list
    ? value.map((item, index) => [index, item])
    : Object.entries(value);
  if (entries.length === 0) {
    return (
      <div>
        <Label name={name} />
        {list ? "[]" : "{}"}
      </div>
    );
  }
  return (
    <details open={depth < OPEN_DEPTH}>
      <summary>
        <Label name={name} />
        <span className="meta">{describeSize(entries.length, list)}</span>
      </summary>
      <ul>
        {entries.map(([key, item]) => (
          <li key={key}>
            <Branch value={item} name={key} depth={depth + 1} />
          </li>
        ))}
      </ul>
    </details>
  );
}
