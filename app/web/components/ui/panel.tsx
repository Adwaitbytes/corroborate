import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * A dark ink card on the parchment page. In dark mode the page itself is ink, so the card lifts to the
 * card tone with a hairline instead.
 */
export const INK_PANEL =
  "bg-ink text-parchment ring-1 ring-ink dark:bg-card dark:ring-border shadow-[0_1px_0_color-mix(in_oklab,var(--ink)_8%,transparent),0_24px_48px_-28px_color-mix(in_oklab,var(--ink)_55%,transparent)] dark:shadow-none";

/** Display-serif h2 shared by every product page. */
export const H2_CLASS =
  "mt-3 font-display text-d2 text-balance";

/** Light ultramarine that keeps AA contrast on the ink card in both themes. */
export const INK_ACCENT = "text-[color-mix(in_oklab,var(--primary)_38%,var(--parchment))]";

export function InkPanel({ className, ...props }: ComponentProps<"section">) {
  return <section className={cn("rounded-xl", INK_PANEL, className)} {...props} />;
}

/** Small uppercase sans label, matching `.eyebrow`. `tone="ink"` for use on an ink panel. */
export function Eyebrow({
  className,
  tone = "page",
  as: Tag = "p",
  ...props
}: ComponentProps<"p"> & { tone?: "page" | "ink"; as?: "p" | "h2" | "h3" | "h4" | "span" | "dt" }) {
  return (
    <Tag
      className={cn(
        "text-[12px] leading-[1.3] font-medium tracking-[0.08em] uppercase",
        tone === "ink" ? "text-parchment/60" : "text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}

/** A label chip: hairline border, small uppercase text. */
export function Chip({ className, ...props }: ComponentProps<"span">) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] leading-none font-medium tracking-[0.08em] uppercase",
        className,
      )}
      {...props}
    />
  );
}

/** Section heading used across product pages: an eyebrow over a display-serif h2. */
export function SectionHeading({
  id,
  eyebrow,
  title,
  aside,
  className,
}: {
  id: string;
  eyebrow: string;
  title: string;
  aside?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap items-end justify-between gap-x-6 gap-y-2", className)}>
      <div>
        <Eyebrow>{eyebrow}</Eyebrow>
        <h2 id={id} className={H2_CLASS}>
          {title}
        </h2>
      </div>
      {aside ? <div className="text-[14px] text-muted-foreground">{aside}</div> : null}
    </div>
  );
}
