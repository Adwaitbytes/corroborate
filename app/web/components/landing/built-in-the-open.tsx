import { ArrowUpRight } from "lucide-react";
import Image from "next/image";

import caryatids from "@/public/caryatids.webp";

import { LINKS } from "./links";

const ITEMS = [
  {
    eyebrow: "Reproduce",
    title: "Replay every number offline",
    body: "Every model call is cached by a hash of its request and published. make cache, then make eval: all 13 arms, 3 runs each, no API key.",
    cta: "Replay cache on Hugging Face",
    href: LINKS.cache,
  },
  {
    eyebrow: "Upstream",
    title: "SelfGraph fixes, approved",
    body: "Two slow reads we hit on HydraDB, filed as issues #1597 and #1598. A HydraDB maintainer reproduced both and approved the fixes. Our PRs are open, awaiting review.",
    cta: "PR #1623",
    href: LINKS.pr1623,
    extra: { label: "PR #1624", href: LINKS.pr1624 },
  },
  {
    eyebrow: "Licence",
    title: "MIT, all of it",
    body: "The code, the preregistration, the results and the replay cache. MedEvidence itself is MIT-licensed.",
    cta: "Source on GitHub",
    href: LINKS.repo,
  },
] as const;

export function BuiltInTheOpen() {
  return (
    <section aria-labelledby="open-heading" className="relative isolate overflow-hidden border-t border-dashed border-[#f2e8d5]/20 bg-[#0b1a7a] text-[#f2e8d5]">
      <Image src={caryatids} alt="" fill sizes="100vw" placeholder="blur" className="-z-20 object-cover object-left" />
      <div className="absolute inset-0 -z-10 bg-gradient-to-l from-[#0b1a7a] via-[#0b1a7a]/80 to-[#0b1a7a]/20 max-md:bg-[#0b1a7a]/80" />
      <div className="absolute inset-x-0 top-0 -z-10 h-40 bg-gradient-to-b from-[#0b1a7a] to-transparent" />
      <div className="mx-auto max-w-[1240px] px-5 py-32 sm:px-8 sm:py-44">
      <div className="reveal ml-auto max-w-2xl md:text-right">
        <p className="eyebrow text-[#f2e8d5]/70">Built in the open</p>
        <h2 id="open-heading" className="display mt-5 text-[2.6rem] sm:text-[4rem]">
          Check our work, <span className="text-[#f2e8d5]/55">not our word.</span>
        </h2>
      </div>
      <ul className="reveal mt-14 grid gap-px overflow-hidden rounded-[10px] border border-border bg-border text-card-foreground shadow-[0_40px_80px_-40px_rgba(0,0,0,0.6)] md:ml-auto md:max-w-[1000px] md:grid-cols-3">
        {ITEMS.map((item) => (
          <li key={item.title} className="flex flex-col bg-card p-6 sm:p-8">
            <p className="eyebrow">{item.eyebrow}</p>
            <h3 className="mt-6 font-display text-[1.9rem] leading-[1.05] tracking-[-0.015em]">{item.title}</h3>
            <p className="mt-3 flex-1 text-[14.5px] leading-relaxed text-muted-foreground">{item.body}</p>
            <div className="mt-8 flex flex-wrap gap-x-5 gap-y-2">
            <a
              href={item.href}
              target="_blank"
              rel="noreferrer"
              className="group inline-flex items-center gap-1.5 self-start rounded-sm text-[14px] font-medium text-primary underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              {item.cta}
              <ArrowUpRight
                className="size-3.5 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                aria-hidden
              />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
              {"extra" in item ? (
              <a
              href={item.extra.href}
              target="_blank"
              rel="noreferrer"
              className="group inline-flex items-center gap-1.5 self-start rounded-sm text-[14px] font-medium text-primary underline-offset-4 hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              {item.extra.label}
              <ArrowUpRight
                className="size-3.5 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                aria-hidden
              />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
      </div>
    </section>
  );
}
