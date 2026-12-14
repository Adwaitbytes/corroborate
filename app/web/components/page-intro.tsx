import type { ReactNode } from "react";

import { HalftoneHero, type HeroImage } from "@/components/ui/halftone-hero";

type PageIntroProps = {
  title: string;
  eyebrow?: string;
  image?: HeroImage;
  children: ReactNode;
};

/** Page intro on a full-bleed halftone band, in the same language as the landing hero. */
export function PageIntro({ title, eyebrow, image = "aqueduct", children }: PageIntroProps) {
  return (
    <HalftoneHero image={image} eyebrow={eyebrow} title={title} size="band">
      {children}
    </HalftoneHero>
  );
}
