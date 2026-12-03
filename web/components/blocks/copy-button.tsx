"use client";

import { useEffect, useState } from "react";

const RESET_MS = 1600;

/** The "Copy" control at the end of a block's caption. */
export function CopyButton({ text }: { text: string }) {
  const [label, setLabel] = useState("Copy");

  useEffect(() => {
    if (label === "Copy") return;
    const timer = setTimeout(() => setLabel("Copy"), RESET_MS);
    return () => clearTimeout(timer);
  }, [label]);

  return (
    <button
      type="button"
      className="copy"
      aria-live="polite"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setLabel("Copied");
        } catch {
          setLabel("Blocked");
        }
      }}
    >
      {label}
    </button>
  );
}
