import { ArrowRight, ArrowUpRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { Mark } from "@/components/mark";
import heroArt from "@/public/hero-laurel.webp";

import { arrowBox, linkButton } from "./link-button";

const PILL_LINKS = [
  { href: "/check", label: "Check" },
  { href: "/benchmark", label: "Benchmark" },
  { href: "/method", label: "Method" },
  { href: "/parity", label: "Parity" },
] as const;

export function Hero() {
  return (
    <section aria-labelledby="hero-heading" className="px-3 pt-3 sm:px-5 sm:pt-5">
      <div className="frame relative isolate mx-auto h-[min(74svh,720px)] min-h-[440px] max-w-[1400px] overflow-hidden bg-[#1e3bd6]">
        <Image
          src={heroArt}
          alt="Halftone classical statue with a laurel wreath, in ultramarine and parchment"
          fill
          priority
          placeholder="blur"
          sizes="(min-width: 1400px) 1400px, 100vw"
          quality={70}
          className="hero-art object-cover object-[72%_30%]"
        />
        <div className="absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-[#0b1a7a]/50 to-transparent" />

        <div className="hero-in absolute inset-x-3 top-3 flex items-start justify-between gap-3 sm:inset-x-5 sm:top-5 [--d:120ms]">
          <div className="flex items-stretch bg-[#f2e8d5] text-[#0e1440] shadow-[0_10px_30px_-12px_rgba(11,26,122,0.6)]">
            <Link
              href="/"
              className="flex items-center gap-2 px-3.5 py-2.5 focus-visible:ring-2 focus-visible:ring-[#0e1440] focus-visible:outline-none focus-visible:ring-inset"
            >
              <Mark className="text-[#1e3bd6]" />
              <span className="font-display text-[22px] leading-none tracking-[-0.015em]">Corroborate</span>
            </Link>
            <nav aria-label="Hero" className="hidden items-center border-l border-[#0e1440]/12 px-2 lg:flex">
              {PILL_LINKS.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  className="px-2.5 py-2 font-mono text-[11px] tracking-[0.12em] text-[#0e1440]/70 uppercase transition-colors hover:text-[#0e1440] focus-visible:ring-2 focus-visible:ring-[#0e1440] focus-visible:outline-none"
                >
                  {link.label}
                </Link>
              ))}
            </nav>
          </div>
          <div className="flex items-stretch gap-1.5">
            <a
              href="https://github.com/Adwaitbytes/corroborate"
              target="_blank"
              rel="noreferrer"
              className="hidden items-center gap-1 bg-[#0e1440] px-3.5 font-mono text-[11px] tracking-[0.12em] text-[#f2e8d5] uppercase transition-colors hover:bg-[#0b1a7a] focus-visible:ring-2 focus-visible:ring-[#f2e8d5] focus-visible:outline-none sm:inline-flex"
            >
              GitHub
              <ArrowUpRight className="size-3" aria-hidden />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
            <Link
              href="/check"
              className="group inline-flex items-center gap-3 bg-[#f2e8d5] py-1.5 pr-1.5 pl-3.5 text-[13px] font-medium text-[#0e1440] shadow-[0_10px_30px_-12px_rgba(11,26,122,0.6)] focus-visible:ring-2 focus-visible:ring-[#f2e8d5] focus-visible:ring-offset-2 focus-visible:ring-offset-[#1e3bd6] focus-visible:outline-none"
            >
              Check a claim
              <span className={arrowBox}>
                <ArrowUpRight className="size-3.5" aria-hidden />
              </span>
            </Link>
          </div>
        </div>

        <p className="hero-in absolute bottom-5 left-5 max-w-[30ch] font-mono text-[10.5px] tracking-[0.14em] text-[#f2e8d5]/85 uppercase sm:bottom-7 sm:left-7 [--d:300ms]">
          329 studies · 284 questions · 13 arms, preregistered
        </p>
      </div>

      <div className="mx-auto grid max-w-[1400px] gap-10 px-2 pt-12 pb-4 sm:px-4 sm:pt-16 lg:grid-cols-[1.35fr_1fr] lg:items-end lg:gap-16 lg:px-6">
        <div>
          <p className="hero-in inline-flex items-center gap-2 bg-[#0e1440] px-2.5 py-1.5 font-mono text-[10.5px] tracking-[0.14em] text-[#f2e8d5] uppercase dark:bg-[#efe4cc] dark:text-[#070b26] [--d:0ms]">
            <span className="size-1.5 bg-[#8fa2ff] dark:bg-[#1e3bd6]" aria-hidden />
            HydraDB × SelfGraph · MedEvidence (ICLR 2026)
          </p>
          <h1 id="hero-heading" className="hero-in display mt-6 text-[clamp(3rem,7vw,6.75rem)] [--d:80ms]">
            Every clinical claim, <span className="tail">traced to the trial behind it.</span>
          </h1>
        </div>
        <div className="hero-in lg:pb-3 [--d:180ms]">
          <p className="max-w-[46ch] text-[16px] leading-[1.6] text-muted-foreground sm:text-[17px]">
            A verdict with a verbatim quote and publication date from each trial, and the graph path that led there. When
            the evidence is missing, it abstains.
          </p>
          <div className="mt-8 flex flex-wrap gap-2.5">
            <Link href="/check" className={linkButton({ tone: "ink" })}>
              Check a claim
              <ArrowRight className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden />
            </Link>
            <Link href="/benchmark" className={linkButton({ tone: "parchment" })}>
              See the evidence
              <span className={arrowBox}>
                <ArrowUpRight className="size-3.5" aria-hidden />
              </span>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
