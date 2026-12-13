import Link from "next/link";

import { NavLinks } from "@/components/nav-links";
import { ThemeToggle } from "@/components/theme-toggle";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/85 backdrop-blur-md supports-[backdrop-filter]:bg-background/70">
      <div className="mx-auto flex h-14 max-w-3xl items-center gap-2 px-4 sm:gap-6 sm:px-8">
        <Link
          href="/"
          className="flex items-center gap-2 rounded-sm text-[15px] font-semibold tracking-[-0.01em] focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          <Mark />
          <span className="max-sm:sr-only">Corroborate</span>
        </Link>
        <NavLinks />
        <div className="ml-auto">
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

function Mark() {
  // Two sources converging on one claim: the product in one glyph.
  return (
    <svg viewBox="0 0 20 20" className="size-5 text-primary" aria-hidden>
      <path d="M3 4.5 10 14M17 4.5 10 14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" fill="none" />
      <circle cx="3" cy="4.5" r="1.9" fill="currentColor" />
      <circle cx="17" cy="4.5" r="1.9" fill="currentColor" />
      <circle cx="10" cy="15.5" r="2.6" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}
