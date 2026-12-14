import { ArrowRight } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import heroArt from "@/public/hero-laurel.webp";

import { linkButton } from "./link-button";

export function Hero() {
  return (
    <section aria-labelledby="hero-heading" className="relative isolate overflow-hidden bg-[#1e3bd6] text-[#f2e8d5]">
      <Image
        src={heroArt}
        alt=""
        fill
        priority
        placeholder="blur"
        sizes="100vw"
        className="hero-art -z-20 object-cover object-[78%_30%] max-lg:opacity-60 lg:object-[right_30%]"
      />
      <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#1a33c4] via-[#1e3bd6]/70 to-transparent max-lg:via-[#1e3bd6]/80" />
      <div className="absolute inset-x-0 bottom-0 -z-10 h-40 bg-gradient-to-b from-transparent to-background" />

      <div className="mx-auto max-w-[1400px] px-3 pt-3 pb-24 sm:px-5 sm:pt-5 sm:pb-32">
        <div className="frame frame-light px-6 pt-16 pb-14 sm:px-12 sm:pt-24 lg:min-h-[min(760px,calc(100svh-7rem))] lg:px-16 lg:pt-28">
          <p className="hero-in font-mono text-[11px] tracking-[0.16em] text-[#f2e8d5]/80 uppercase [--d:0ms]">
            HydraDB × SelfGraph <span className="px-1.5 text-[#f2e8d5]/45">/</span> MedEvidence (ICLR 2026)
          </p>
          <h1
            id="hero-heading"
            className="hero-in display mt-7 max-w-[12.5ch] text-[clamp(3.1rem,7.6vw,7.25rem)] [--d:80ms]"
          >
            Every clinical claim, <span className="text-[#f2e8d5]/55">traced to the trial behind it.</span>
          </h1>
          <p className="hero-in mt-8 max-w-[44ch] text-[16px] leading-[1.6] text-[#f2e8d5]/85 sm:text-[17px] [--d:160ms]">
            Ask whether a treatment raises, lowers or leaves an outcome unchanged. Corroborate answers with a verdict, a
            verbatim quote and publication date from each trial, and the graph path that led there. When the evidence is
            missing, it abstains.
          </p>
          <div className="hero-in mt-10 flex flex-wrap gap-3 [--d:240ms]">
            <Link href="/check" className={linkButton({ tone: "onDeepPrimary" })}>
              Check a claim
              <ArrowRight className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" aria-hidden />
            </Link>
            <Link href="/benchmark" className={linkButton({ tone: "onDeepOutline" })}>
              See the evidence
            </Link>
          </div>
          <dl className="hero-in mt-20 grid max-w-md grid-cols-3 gap-6 border-t border-dashed border-[#f2e8d5]/30 pt-5 font-mono text-[10.5px] tracking-[0.12em] text-[#f2e8d5]/75 uppercase [--d:320ms]">
            {[
              ["Studies", "329"],
              ["Questions", "284"],
              ["Arms tested", "13"],
            ].map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd className="mt-1.5 font-display text-[30px] leading-none tracking-normal text-[#f2e8d5] normal-case">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}
