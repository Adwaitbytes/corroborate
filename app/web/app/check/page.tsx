import type { Metadata } from "next";
import Image from "next/image";

import { ClaimChecker } from "@/components/checker/claim-checker";
import bust from "@/public/hippocrates-halftone.webp";

export const metadata: Metadata = { title: "Check a claim" };

export default function CheckPage() {
  return (
    <div className="mx-auto max-w-[1240px] px-5 pt-14 pb-28 sm:px-8 sm:pt-20">
      <div className="grid items-end gap-10 lg:grid-cols-[1fr_260px]">
        <header>
          <p className="eyebrow">Check a claim · 329 studies</p>
          <h1 className="display mt-5 max-w-[19ch] text-[3rem] sm:text-[4.5rem]">
            Check a clinical claim <span className="tail">against the trials behind it.</span>
          </h1>
          <p className="mt-6 max-w-[60ch] text-[16px] leading-relaxed text-muted-foreground sm:text-[17px]">
            Corroborate walks an evidence graph of 329 clinical studies. Each verdict shows the studies, verbatim quotes
            and publication dates it rests on, and it abstains when the evidence isn&apos;t there.
          </p>
        </header>
        <div className="frame relative hidden aspect-[5/6] overflow-hidden lg:block">
          <Image src={bust} alt="" fill sizes="260px" placeholder="blur" className="object-cover object-top" />
        </div>
      </div>
      <div className="mt-12 max-w-3xl border-t border-dashed border-foreground/20 pt-10">
        <ClaimChecker />
      </div>
    </div>
  );
}
