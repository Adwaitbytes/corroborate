import { cva, type VariantProps } from "class-variance-authority";

export const linkButton = cva(
  "group inline-flex h-11 items-center gap-2 rounded-[6px] px-5 text-[14px] font-medium tracking-[-0.005em] transition-[background-color,color,border-color,transform] duration-200 ease-out focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none active:translate-y-px",
  {
    variants: {
      tone: {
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
