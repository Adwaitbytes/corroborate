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
      { label: "For teams", href: "/for-teams" },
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
      { label: "Upstream fixes", href: LINKS.upstream, external: true },
    ],
  },
];

const linkClass =
  "inline-flex items-center gap-1 rounded-sm text-[15px] text-muted-foreground transition-colors duration-150 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none";

export function SiteFooter() {
  return (
    <footer className="relative isolate mt-auto overflow-hidden">
      <div className="container-x relative z-10 pt-(--section)">
        <div className="frame grid gap-14 px-6 py-10 sm:px-10 sm:py-12 lg:grid-cols-[1fr_auto] lg:gap-24">
          <div className="max-w-sm">
            <Link
              href="/"
              className="inline-flex items-center gap-2.5 rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              <Mark className="size-6" />
              <span className="font-display text-[32px] leading-none tracking-[-0.015em]">Corroborate</span>
            </Link>
            <p className="mt-5 text-base text-muted-foreground">
              Checks a clinical claim against the trials behind it, and says so when the evidence is missing. Decision
              support for reviewers, not medical advice.
            </p>
          </div>
          <nav aria-label="Footer" className="grid grid-cols-2 gap-x-14 gap-y-10 sm:grid-cols-3">
            {COLUMNS.map((column) => (
              <div key={column.title}>
                <h2 className="text-[13px] font-medium text-foreground">{column.title}</h2>
                <ul className="mt-4 grid gap-y-3">
                  {column.links.map((link) => (
                    <li key={link.label}>
                      {link.external ? (
                        <a href={link.href} target="_blank" rel="noreferrer" className={linkClass}>
                          {link.label}
                          <ArrowUpRight className="size-3.5 opacity-60" aria-hidden />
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
        <div className="mt-10 flex flex-col gap-2 border-t border-foreground/12 py-5 text-[13px] text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <p>Halftones by @alimdesigner_. Bust: Wellcome Collection, CC BY 4.0. Footer art: engraving derived from an AI image generated with Pollinations.ai (FLUX), processed by app/web/scripts/engrave.py.</p>
          <p className="shrink-0 sm:whitespace-nowrap">© 2026 · MIT · Built by Adwait Keshari</p>
        </div>
      </div>

      <div className="relative -mt-8 sm:-mt-24" aria-hidden>
        <Image src={dune} alt="" sizes="100vw" className="block h-auto w-full dark:hidden" />
        <Image src={duneDark} alt="" sizes="100vw" className="hidden h-auto w-full dark:block" />
        <div className="absolute inset-x-0 top-0 h-1/4 bg-gradient-to-b from-background to-transparent" />
      </div>
    </footer>
  );
}
