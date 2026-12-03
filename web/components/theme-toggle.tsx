"use client";

import { useEffect, useState } from "react";

import { applyTheme, otherTheme, parseTheme, type Theme } from "@/lib/theme";

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>("dark");

  useEffect(() => {
    // Read what the head script applied; the server always renders the dark default.
    // eslint-disable-next-line react-hooks/set-state-in-effect -- syncing from the DOM once
    setTheme(parseTheme(document.documentElement.dataset.theme));
  }, []);

  const next = otherTheme(theme);
  return (
    <button
      type="button"
      className="theme whitespace-nowrap max-sm:px-2.5"
      aria-label={`Switch to ${next} theme`}
      onClick={() => {
        applyTheme(document.documentElement, next, storage());
        setTheme(next);
      }}
    >
      {next === "light" ? "Light" : "Dark"}
    </button>
  );
}
