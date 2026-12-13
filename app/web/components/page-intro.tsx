import type { ReactNode } from "react";

export function PageIntro({ title, children }: { title: string; children: ReactNode }) {
  return (
    <header>
      <h1 className="text-[2.25rem] leading-[1.1] font-semibold tracking-[-0.03em] sm:text-[2.5rem]">{title}</h1>
      <p className="mt-4 max-w-[62ch] text-[16px] leading-relaxed text-muted-foreground sm:text-[17px]">{children}</p>
    </header>
  );
}
