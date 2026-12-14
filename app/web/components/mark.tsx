import { cn } from "@/lib/utils";

/** Two sources converging on one claim: the product in one glyph. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 20 20" className={cn("size-5 text-primary", className)} aria-hidden>
      <path d="M3 4.5 10 14M17 4.5 10 14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" fill="none" />
      <circle cx="3" cy="4.5" r="1.9" fill="currentColor" />
      <circle cx="17" cy="4.5" r="1.9" fill="currentColor" />
      <circle cx="10" cy="15.5" r="2.6" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}
