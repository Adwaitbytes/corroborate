"use client";

import { ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/check", label: "Check" },
  { href: "/benchmark", label: "Benchmark" },
  { href: "/method", label: "Method" },
  { href: "/parity", label: "Parity" },
] as const;

const item =
  "relative rounded-[4px] px-2.5 py-2 font-mono text-[11.5px] tracking-[0.12em] whitespace-nowrap uppercase transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none";

export function NavLinks({ className }: { className?: string }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Primary" className={cn("flex items-center gap-0.5 overflow-x-auto", className)}>
      {LINKS.map(({ href, label }) => {
        const active = pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              item,
              active ? "text-foreground" : "text-muted-foreground hover:text-foreground",
              active &&
                "after:absolute after:inset-x-2.5 after:bottom-1 after:h-px after:bg-primary after:content-['']",
            )}
          >
            {label}
          </Link>
        );
      })}
      <a
        href="https://github.com/Adwaitbytes/corroborate"
        target="_blank"
        rel="noreferrer"
        className={cn(item, "inline-flex items-center gap-1 text-muted-foreground hover:text-foreground")}
      >
        GitHub
        <ArrowUpRight className="size-3" aria-hidden />
        <span className="sr-only">(opens in a new tab)</span>
      </a>
    </nav>
  );
}
