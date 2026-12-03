"use client";

import { CopyButton } from "@/components/blocks/copy-button";
import { useHydrated } from "@/components/blocks/use-hydrated";
import { highlight } from "@/lib/ink";

/** Source text in a titled block, highlighted by shade and slant once the page is live. */
export function CodeBlock({
  title,
  source,
  lang,
}: {
  title: string;
  source: string;
  lang: string;
}) {
  const hydrated = useHydrated();
  const tokens = hydrated ? highlight(source, lang) : [["", source] as const];
  return (
    <figure className="block">
      <figcaption>
        <span>{title}</span>
        <CopyButton text={source} />
      </figcaption>
      <pre>
        <code>
          {tokens.map(([kind, text], i) =>
            kind ? (
              <span key={i} className={`t-${kind}`}>
                {text}
              </span>
            ) : (
              text
            ),
          )}
        </code>
      </pre>
    </figure>
  );
}
