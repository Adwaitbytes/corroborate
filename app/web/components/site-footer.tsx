import { ArrowUpRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { LINKS } from "@/components/landing/links";
import { Mark } from "@/components/mark";
import duneDark from "@/public/footer-dune-dark.webp";
import dune from "@/public/footer-dune.webp";

type FooterLink = { label: string; href: string; external?: boolean };

const COLUMNS: { title: string; links: FooterLink[] }[] = [
  {
    title: "Product",
    links: [
      { label: "Check a claim", href: "/check" },
      { label: "Benchmark", href: "/benchmark" },
      { label: "Method", href: "/method" },
      { label: "Parity", href: "/parity" },
    ],
  },
  {
    title: "Evidence",
    links: [
      { label: "README", href: LINKS.readme, external: true },
      { label: "Analysis", href: LINKS.analysis, external: true },
      { label: "Preregistration", href: LINKS.preregistration, external: true },
      { label: "Reproduce", href: LINKS.reproduce, external: true },
    ],
  },
  {
    title: "Open source",
    links: [
      { label: "GitHub", href: LINKS.repo, external: true },
      { label: "Replay cache", href: LINKS.cache, external: true },
      { label: "SelfGraph #1597", href: LINKS.issue1597, external: true },
      { label: "SelfGraph #1598", href: LINKS.issue1598, external: true },
      { label: "PR #1623 (open)", href: LINKS.pr1623, external: true },
      { label: "PR #1624 (open)", href: LINKS.pr1624, external: true },
    ],
  },
];

const linkClass =
  "inline-flex items-center gap-1 rounded-sm font-display text-[19px] leading-tight text-muted-foreground transition-colors duration-150 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none";

export function SiteFooter() {
  return (
    <footer className="relative isolate mt-auto overflow-hidden">
      <div className="relative z-10 mx-auto max-w-[1240px] px-5 pt-20 sm:px-8 sm:pt-28">
        <div className="grid gap-14 lg:grid-cols-[1fr_auto] lg:gap-24">
          <div className="max-w-sm">
            <Link
              href="/"
              className="inline-flex items-center gap-2.5 rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              <Mark className="size-6" />
              <span className="font-display text-[32px] leading-none tracking-[-0.015em]">Corroborate</span>
            </Link>
            <p className="mt-5 text-[15px] leading-relaxed text-muted-foreground">
              Checks a clinical claim against the trials behind it, and says so when the evidence is missing.
            </p>
            <p className="mt-6 font-mono text-[11.5px] tracking-[0.08em] text-muted-foreground uppercase">
              © 2026 · MIT · Built by Adwait Keshari
            </p>
          </div>
          <nav aria-label="Footer" className="grid grid-cols-2 gap-x-14 gap-y-10 sm:grid-cols-3">
            {COLUMNS.map((column) => (
              <div key={column.title}>
                <h2 className="font-display text-[22px] leading-none text-foreground">{column.title}</h2>
                <ul className="mt-5 space-y-3">
                  {column.links.map((link) => (
                    <li key={link.label}>
                      {link.external ? (
                        <a href={link.href} target="_blank" rel="noreferrer" className={linkClass}>
                          {link.label}
                          <ArrowUpRight className="size-3 opacity-50" aria-hidden />
                          <span className="sr-only">(opens in a new tab)</span>
                        </a>
                      ) : (
                        <Link href={link.href} className={linkClass}>
                          {link.label}
                        </Link>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>
      </div>

      <div className="relative -mt-2 sm:-mt-10 lg:-mt-24" aria-hidden>
        <Image
          src={dune}
          alt=""
          sizes="100vw"
          className="block h-auto w-full dark:hidden"
        />
        <Image
          src={duneDark}
          alt=""
          sizes="100vw"
          className="hidden h-auto w-full dark:block"
        />
        <div className="absolute inset-x-0 top-0 h-1/4 bg-gradient-to-b from-background to-transparent" />
      </div>
      <p className="absolute right-5 bottom-3 font-mono text-[10px] tracking-[0.06em] text-foreground/55 sm:right-8">
        Footer art: Yasir Noori · Halftones: @alimdesigner_
      </p>
    </footer>
  );
}
