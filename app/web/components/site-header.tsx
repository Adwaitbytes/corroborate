import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { GitHubIcon } from "@/components/github-icon";
import { HeaderShell } from "@/components/header-shell";
import { arrowNudge, linkButton } from "@/components/landing/link-button";
import { Mark } from "@/components/mark";
import { NavLinks } from "@/components/nav-links";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";

const onArt = "group-data-[overlay=true]/header:text-[#f2e8d5]";

export function SiteHeader() {
  return (
    <HeaderShell>
      <div className="container-x flex h-16 items-center gap-3">
        <Link
          href="/"
          className={cn(
            "-ml-1 flex items-center gap-2.5 rounded-sm px-1 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
            onArt,
          )}
        >
          <Mark className="group-data-[overlay=true]/header:text-[#f2e8d5]" />
          <span className="font-display text-[24px] leading-none tracking-[-0.015em]">Corroborate</span>
        </Link>
        <NavLinks className="mx-auto max-lg:hidden" />
        <div className="ml-auto flex items-center gap-1 lg:ml-0">
          <a
            href="https://github.com/Adwaitbytes/corroborate"
            target="_blank"
            rel="noreferrer"
            aria-label="Corroborate on GitHub (opens in a new tab)"
            className={cn(
              "inline-flex size-9 items-center justify-center rounded-[6px] text-muted-foreground transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none group-data-[overlay=true]/header:text-[#f2e8d5]/80 group-data-[overlay=true]/header:hover:text-[#f2e8d5]",
            )}
          >
            <GitHubIcon />
          </a>
          <ThemeToggle />
          <Link
            href="/check"
            className={cn(
              linkButton({ tone: "primary" }),
              "ml-1 h-9 px-4 whitespace-nowrap max-[400px]:hidden group-data-[overlay=true]/header:bg-[#f2e8d5] group-data-[overlay=true]/header:text-[#0e1440]",
            )}
          >
            Check a claim
            <ArrowRight className={arrowNudge} aria-hidden />
          </Link>
        </div>
      </div>
      <NavLinks className="container-x border-t border-foreground/12 py-1 lg:hidden group-data-[overlay=true]/header:hidden" />
    </HeaderShell>
  );
}
