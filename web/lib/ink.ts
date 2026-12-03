/**
 * The shared design system's script, `public/ink.js`, seen from React.
 *
 * The script loads in <head> and puts `window.ink` in place before any component renders.
 * Components keep its markup and classes and call these functions themselves, so the script
 * never changes markup React owns. Without it the text still reads: plain, unsorted, unstyled.
 */

/** A run of source text and its kind ("" for plain text); joined, the texts give the source back. */
export type Token = [kind: string, text: string];

export interface Ink {
  tokens(source: string, lang: string | undefined): Token[];
  compare(a: string, b: string, down?: boolean): number;
  theme(button: HTMLButtonElement): void;
}

declare global {
  interface Window {
    ink?: Ink;
  }
}

/** The script's functions in a browser; undefined on the server or if the script did not load. */
export function loadedInk(): Ink | undefined {
  return typeof window === "undefined" ? undefined : window.ink;
}

/** The tokens to render: highlighted by the script when it is there, one plain run otherwise. */
export function highlight(source: string, lang: string | undefined, ink = loadedInk()): Token[] {
  return ink ? ink.tokens(source, lang) : [["", source]];
}

/** Order two table cells the way the script does, with a plain numeric-aware fallback;
 * empty cells go last either way. */
export function compareCells(a: string, b: string, down = false, ink = loadedInk()): number {
  if (ink) return ink.compare(a, b, down);
  if (!a || !b) return a ? -1 : b ? 1 : 0;
  const order = a.localeCompare(b, undefined, { numeric: true });
  return down ? -order : order;
}
