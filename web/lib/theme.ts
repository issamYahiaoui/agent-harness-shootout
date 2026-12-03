/** Dark is the default for everyone; a visitor can switch to light and the choice is kept. */
export type Theme = "dark" | "light";

export const THEME_STORAGE_KEY = "theme";

/** Runs in <head> before first paint, so a light-theme visitor never sees a dark flash. */
export const THEME_INIT_SCRIPT = `try{if(localStorage.getItem("${THEME_STORAGE_KEY}")==="light")document.documentElement.dataset.theme="light"}catch(e){}`;

export function parseTheme(value: string | null | undefined): Theme {
  return value === "light" ? "light" : "dark";
}

export function otherTheme(theme: Theme): Theme {
  return theme === "light" ? "dark" : "light";
}

/** Sets the theme on <html> and remembers it; storage may be unavailable (private mode). */
export function applyTheme(root: HTMLElement, theme: Theme, storage: Storage | null): void {
  if (theme === "light") root.dataset.theme = "light";
  else delete root.dataset.theme;
  try {
    storage?.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Not remembered, but the switch still applies to this page.
  }
}
