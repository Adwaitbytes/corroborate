import { cva, type VariantProps } from "class-variance-authority";

export const linkButton = cva(
  "group inline-flex h-11 items-center gap-2 rounded-[2px] px-5 text-[14px] font-medium tracking-[-0.005em] transition-[background-color,color,border-color,transform] duration-200 ease-out focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none active:translate-y-px",
  {
    variants: {
      tone: {
        ink: "bg-[#0e1440] text-[#f2e8d5] hover:bg-[#0b1a7a] focus-visible:ring-ring focus-visible:ring-offset-background dark:bg-[#8fa2ff] dark:text-[#070b26] dark:hover:bg-[#b4c1ff]",
        parchment:
          "bg-[#f2e8d5] pr-1.5 text-[#0e1440] shadow-[inset_0_0_0_1px_rgba(14,20,64,0.12)] hover:bg-[#ebdfc6] focus-visible:ring-ring focus-visible:ring-offset-background",
        primary:
          "bg-primary text-primary-foreground hover:bg-primary-deep focus-visible:ring-ring focus-visible:ring-offset-background dark:hover:bg-[#b4c1ff]",
        outline:
          "border border-foreground/25 text-foreground hover:border-foreground/60 hover:bg-foreground/[0.04] focus-visible:ring-ring focus-visible:ring-offset-background",
        onDeepPrimary:
          "bg-[#f2e8d5] text-[#0b1a7a] hover:bg-white focus-visible:ring-[#f2e8d5] focus-visible:ring-offset-[#1e3bd6]",
        onDeepOutline:
          "border border-[#f2e8d5]/35 text-[#f2e8d5] hover:border-[#f2e8d5]/80 hover:bg-[#f2e8d5]/[0.06] focus-visible:ring-[#f2e8d5] focus-visible:ring-offset-[#1e3bd6]",
      },
    },
    defaultVariants: { tone: "primary" },
  },
);

export type LinkButtonTone = VariantProps<typeof linkButton>["tone"];

/** The square ink box with an arrow that ends a parchment button. */
export const arrowBox =
  "inline-flex size-8 items-center justify-center bg-[#0e1440] text-[#f2e8d5] transition-transform duration-200 ease-out group-hover:translate-x-0.5";
