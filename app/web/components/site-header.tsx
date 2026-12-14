import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { HeaderShell } from "@/components/header-shell";
import { linkButton } from "@/components/landing/link-button";
import { Mark } from "@/components/mark";
import { NavLinks } from "@/components/nav-links";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";

export function SiteHeader() {
  return (
    <HeaderShell className="sticky top-0 z-40 border-b border-dashed border-foreground/15 bg-background/80 backdrop-blur-md supports-[backdrop-filter]:bg-background/70">
      <div className="mx-auto flex h-16 max-w-[1240px] items-center gap-3 px-5 sm:px-8">
        <Link
          href="/"
          className="-ml-1 flex items-center gap-2.5 rounded-sm px-1 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          <Mark />
          <span className="font-display text-[24px] leading-none tracking-[-0.015em]">Corroborate</span>
        </Link>
        <NavLinks className="mx-auto max-md:hidden" />
        <div className="ml-auto flex items-center gap-1.5 md:ml-0">
          <ThemeToggle />
          <Link href="/check" className={cn(linkButton({ tone: "ink" }), "h-9 px-3.5 text-[13px] max-[380px]:hidden")}>
            Check a claim
            <ArrowRight className="size-3.5 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden />
          </Link>
        </div>
      </div>
      <NavLinks className="border-t border-dashed border-foreground/15 px-4 py-1.5 md:hidden" />
    </HeaderShell>
  );
}
