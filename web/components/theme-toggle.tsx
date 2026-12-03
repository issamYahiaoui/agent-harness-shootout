"use client";

import { useEffect, useRef } from "react";

import { loadedInk } from "@/lib/ink";

/** Buttons already handed to the script; development mounts effects twice. */
const wired = new WeakSet<HTMLButtonElement>();

/** The theme switch: an icon, a sun in dark and a moon in light, wired by the design system. */
export function ThemeToggle() {
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const node = button.current;
    const ink = loadedInk();
    if (!node || !ink || wired.has(node)) return;
    wired.add(node);
    ink.theme(node);
  }, []);

  return (
    <button
      ref={button}
      type="button"
      className="theme"
      aria-label="Light theme"
      title="Light theme"
    />
  );
}
