import { ArrowRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import heroArt from "@/public/hero-laurel.webp";

import { arrowBox, linkButton } from "./link-button";

export function Hero() {
  return (
    <section aria-labelledby="hero-heading" className="px-3 pt-3 sm:px-5 sm:pt-5">
      <div className="frame relative isolate mx-auto h-[min(92svh,880px)] min-h-[600px] max-w-[1400px] overflow-hidden bg-[#1e3bd6] text-[#f2e8d5] dark:border-transparent dark:before:hidden dark:after:hidden">
        <Image
          src={heroArt}
          alt="Halftone classical statue with a laurel wreath, in ultramarine and parchment"
          fill
          priority
          placeholder="blur"
          sizes="(min-width: 1400px) 1400px, 100vw"
         
          className="hero-art -z-20 object-cover object-[78%_20%] lg:object-[72%_30%] dark:brightness-[.82] dark:saturate-[.9]"
        />
        <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#0b1a7a]/90 via-[#0b1a7a]/45 to-transparent max-lg:bg-gradient-to-t max-lg:from-[#0b1a7a]/95 max-lg:via-[#0b1a7a]/60" />

        <div className="absolute inset-x-0 bottom-0">
          <div className="container-x pb-10 sm:pb-14 lg:pb-16">
            <p className="hero-in inline-flex items-center bg-[#0e1440] px-2.5 py-1.5 text-[12px] font-medium tracking-[0.08em] text-[#f2e8d5] uppercase dark:bg-transparent dark:ring-1 dark:ring-[#f2e8d5]/40 [--d:120ms]">
              MedEvidence · ICLR 2026
            </p>
            <h1
              id="hero-heading"
              className="hero-in display mt-6 max-w-[11ch] text-d1 text-[#f2e8d5] [--d:200ms]"
            >
              Every clinical claim, <span className="text-[#c9c2e0]">traced to the trial behind it.</span>
            </h1>
            <div className="hero-in mt-7 flex flex-col gap-8 [--d:300ms]">
              <p className="max-w-[46ch] text-lg text-[#f2e8d5]/85">
                A verdict with a verbatim quote and publication date from each trial, and the graph path that led
                there. When the evidence is missing, it abstains.
              </p>
              <div className="grid gap-3 sm:flex sm:flex-wrap">
                <Link href="/check" className={`${linkButton({ tone: "primaryOnArt" })} max-sm:h-12`}>
                  Check a claim
                  <span className={arrowBox}>
                    <ArrowRight className="size-4" aria-hidden />
                  </span>
                </Link>
                <Link href="/benchmark" className={`${linkButton({ tone: "secondaryOnArt" })} max-sm:h-12`}>
                  See the evidence
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
