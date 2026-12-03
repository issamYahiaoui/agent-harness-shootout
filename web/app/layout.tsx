import type { Metadata } from "next";

import { Nav } from "@/components/nav";
import { THEME_INIT_SCRIPT } from "@/lib/theme";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Shootout", template: "%s · Shootout" },
  description:
    "The same ten agent tasks run through five harnesses, with trajectories, tokens, latency and success side by side.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    // The theme script sets data-theme before React hydrates, so the attribute can differ.
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
        {/* Blocking on purpose: it runs before the body exists, so its on-load pass changes
            nothing React owns, and window.ink is ready for the first render (styles/README.md). */}
        {/* eslint-disable-next-line @next/next/no-sync-scripts -- see above */}
        <script src="/ink.js" />
      </head>
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <Nav />
        <main id="main" className="wrap page">
          {children}
        </main>
      </body>
    </html>
  );
}
