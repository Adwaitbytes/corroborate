import Image from "next/image";
import type { ReactNode } from "react";

type Props = {
  image: "colonnade" | "caryatids" | "ruins";
  eyebrow: string;
  title: string;
  /** Lighter tail of the headline, as on the landing page. */
  tail?: string;
  children: ReactNode;
  /** Optional row under the lede, e.g. headline figures. */
  footer?: ReactNode;
};

/**
 * Full-bleed page hero on duotone halftone art (see public/refs/CREDITS.md). A left-weighted ink overlay keeps
 * the parchment text above AA contrast wherever the image is bright.
 */
export function HalftoneHero({ image, eyebrow, title, tail, children, footer }: Props) {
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
      <div className="absolute inset-x-0 bottom-0 -z-10 h-24 bg-gradient-to-t from-ink/70 to-transparent" aria-hidden />
      <div className="mx-auto max-w-[1240px] px-5 pt-20 pb-16 sm:px-8 sm:pt-28 sm:pb-20">
        <p className="font-mono text-[11px] tracking-[0.14em] text-parchment/75 uppercase">{eyebrow}</p>
        <h1 className="mt-5 max-w-[20ch] font-display text-[3.25rem] leading-[0.95] tracking-[-0.02em] text-balance sm:text-[4.75rem]">
          {title}
          {tail ? <span className="block text-parchment/55">{tail}</span> : null}
        </h1>
        <p className="mt-6 max-w-[56ch] text-[16px] leading-relaxed text-parchment/85 sm:text-[17px]">{children}</p>
        {footer ? <div className="mt-10">{footer}</div> : null}
      </div>
      <p className="absolute right-4 bottom-3 font-mono text-[10px] tracking-[0.08em] text-parchment/55 uppercase">
        Art after @alimdesigner_
      </p>
    </header>
  );
}
