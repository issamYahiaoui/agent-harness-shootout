"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { ThemeToggle } from "@/components/theme-toggle";

const REPO_URL = "https://github.com/issamYahiaoui/agent-harness-shootout";
const ALL_PROJECTS_URL = "https://agent-stack.mr-issam-yahiaoui.workers.dev";

const LINKS = [
  { href: "/", label: "Playground" },
  { href: "/compare", label: "Compare" },
  { href: "/leaderboard", label: "Leaderboard" },
] as const;

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/" || pathname.startsWith("/runs/");
  return pathname.startsWith(href);
}

export function Nav() {
  const pathname = usePathname();
  return (
    <header className="top">
      <div className="wrap">
        <Link href="/" className="brand">
          Shootout
        </Link>
        <nav aria-label="Project">
          <a href={ALL_PROJECTS_URL} data-keep>
            All projects
          </a>
          <a href={REPO_URL} data-keep>
            GitHub
          </a>
        </nav>
        <ThemeToggle />
      </div>
      {/* Section links get a row of their own so they stay visible on a phone. */}
      <div className="wrap sections">
        <nav aria-label="Main">
          {LINKS.map(({ href, label }) => (
            <Link
              key={href}
              href={href}
              data-keep
              aria-current={isActive(pathname, href) ? "page" : undefined}
            >
              {label}
            </Link>
          ))}
        </nav>
      </div>
    </header>
  );
}
