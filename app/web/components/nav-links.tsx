"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/", label: "Check" },
  { href: "/benchmark", label: "Benchmark" },
  { href: "/method", label: "Method" },
  { href: "/parity", label: "Parity" },
] as const;

export function NavLinks() {
  const pathname = usePathname();
  return (
    <nav aria-label="Primary" className="-mx-1 flex items-center gap-0.5 overflow-x-auto">
      {LINKS.map(({ href, label }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "rounded-md px-2 py-1.5 text-[13px] whitespace-nowrap text-muted-foreground sm:px-2.5 sm:text-sm transition-colors duration-150 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              active && "bg-secondary text-foreground",
            )}
          >
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
