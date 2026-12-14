"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/check", label: "Check" },
  { href: "/benchmark", label: "Benchmark" },
  { href: "/method", label: "Method" },
  { href: "/parity", label: "Parity" },
  { href: "/for-teams", label: "For teams" },
] as const;

export function NavLinks({ className }: { className?: string }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Primary" className={cn("flex items-center gap-1 overflow-x-auto", className)}>
      {LINKS.map(({ href, label }) => {
        const active = pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "relative rounded-[4px] px-3 py-2 text-[14px] font-medium whitespace-nowrap transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
              active ? "text-foreground" : "text-muted-foreground hover:text-foreground",
              "group-data-[overlay=true]/header:text-[#f2e8d5]/80 group-data-[overlay=true]/header:hover:text-[#f2e8d5]",
              active && "after:absolute after:inset-x-3 after:bottom-1 after:h-px after:bg-primary after:content-['']",
            )}
          >
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
