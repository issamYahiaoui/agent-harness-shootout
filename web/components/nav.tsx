"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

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
    <header className="border-b">
      <nav
        className="mx-auto flex h-12 max-w-6xl items-center gap-4 px-4 sm:gap-6"
        aria-label="Main"
      >
        <Link href="/" className="font-semibold tracking-tight whitespace-nowrap">
          <span aria-hidden="true">🤺</span>
          <span className="sr-only sm:not-sr-only sm:ml-1.5">Shootout</span>
        </Link>
        <ul className="flex min-w-0 items-center gap-1 overflow-x-auto text-sm">
          {LINKS.map(({ href, label }) => {
            const active = isActive(pathname, href);
            return (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "rounded-md px-2.5 py-1.5 whitespace-nowrap text-muted-foreground transition-colors hover:text-foreground",
                    active && "bg-accent font-medium text-accent-foreground",
                  )}
                >
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
