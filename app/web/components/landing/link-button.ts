import { cva, type VariantProps } from "class-variance-authority";

export const linkButton = cva(
  "group inline-flex h-11 items-center justify-center gap-2 rounded-[2px] px-5 text-[14px] font-medium transition-[background-color,color,box-shadow,transform] duration-200 ease-out focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:outline-none active:translate-y-px",
  {
    variants: {
      tone: {
        primary:
          "bg-[#0e1440] text-[#f2e8d5] hover:bg-[#0b1a7a] focus-visible:ring-ring focus-visible:ring-offset-background dark:bg-[#8fa2ff] dark:text-[#070b26] dark:hover:bg-[#b4c1ff]",
        primaryOnArt:
          "bg-[#f2e8d5] text-[#0e1440] hover:bg-white focus-visible:ring-[#f2e8d5] focus-visible:ring-offset-[#0b1a7a]",
        secondary:
          "bg-transparent text-foreground ring-1 ring-foreground/25 hover:ring-foreground/60 focus-visible:ring-ring focus-visible:ring-offset-background",
        secondaryOnArt:
          "bg-transparent text-[#f2e8d5] ring-1 ring-[#f2e8d5]/40 hover:bg-[#f2e8d5]/[0.08] hover:ring-[#f2e8d5]/80 focus-visible:ring-[#f2e8d5] focus-visible:ring-offset-[#0b1a7a]",
      },
    },
    defaultVariants: { tone: "primary" },
  },
);

export type LinkButtonTone = VariantProps<typeof linkButton>["tone"];

/** The arrow that nudges forward on hover; every primary button ends with it. */
export const arrowNudge = "size-4 transition-transform duration-200 ease-out group-hover:translate-x-0.5";

/** Square ink box around the arrow, used only on the hero's primary button. */
export const arrowBox =
  "-mr-3.5 inline-flex size-8 items-center justify-center bg-[#0e1440] text-[#f2e8d5] transition-transform duration-200 ease-out group-hover:translate-x-0.5";
