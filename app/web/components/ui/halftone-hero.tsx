import Image from "next/image";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type HeroImage = "aqueduct" | "colonnade" | "caryatids" | "ruins" | "amphora";

type Props = {
  image: HeroImage;
  eyebrow?: string;
  title: string;
  children: ReactNode;
  /** `band` is the shorter intro strip used above a tool; `hero` is the full page opener. */
  size?: "hero" | "band";
};

/**
 * Full-bleed page opener on duotone halftone art (see public/refs/CREDITS.md). A left-weighted ink overlay keeps
 * the parchment text above AA contrast wherever the image is bright.
 */
export function HalftoneHero({ image, eyebrow, title, children, size = "hero" }: Props) {
  return (
    <header className="relative isolate overflow-hidden bg-ink text-parchment dark:bg-background">
      <Image
        src={`/refs/${image}.webp`}
        alt=""
        fill
        priority
        sizes="100vw"
        className="-z-20 object-cover object-right motion-safe:animate-in motion-safe:fade-in motion-safe:duration-1000"
      />
      <div
        className="absolute inset-0 -z-10 bg-[linear-gradient(90deg,color-mix(in_oklab,var(--ink)_92%,transparent)_0%,color-mix(in_oklab,var(--ink)_78%,transparent)_45%,color-mix(in_oklab,var(--ink)_20%,transparent)_100%)] max-sm:bg-[color-mix(in_oklab,var(--ink)_82%,transparent)]"
        aria-hidden
      />
      <div
        className={cn(
          "container-x flex flex-col justify-end",
          size === "hero" ? "pt-20 pb-16 sm:pt-28 sm:pb-20" : "min-h-60 pt-14 pb-10 sm:pt-16 sm:pb-12",
        )}
      >
        {eyebrow ? <p className="text-[12px] font-medium tracking-[0.08em] text-parchment/75 uppercase">{eyebrow}</p> : null}
        <h1 className="mt-4 max-w-[20ch] font-display text-d2 text-balance">
          {title}
        </h1>
        <p className="mt-5 max-w-[58ch] text-[16px] leading-relaxed text-parchment/85 sm:text-[17px]">{children}</p>
      </div>
      <p className="absolute right-3 bottom-3 rounded-sm bg-ink/70 px-1.5 py-0.5 text-[12px] text-parchment/75">Art after @alimdesigner_</p>
    </header>
  );
}
