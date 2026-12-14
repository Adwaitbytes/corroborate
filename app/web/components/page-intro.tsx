import type { ReactNode } from "react";

type PageIntroProps = {
  title: string;
  /** Optional lighter-tinted tail of the headline, as on the landing page. */
  tail?: string;
  eyebrow?: string;
  children: ReactNode;
};

export function PageIntro({ title, tail, eyebrow, children }: PageIntroProps) {
  return (
    <header>
      {eyebrow ? <p className="eyebrow mb-5">{eyebrow}</p> : null}
      <h1 className="display text-[3rem] sm:text-[4.25rem]">
        {title}
        {tail ? <span className="tail"> {tail}</span> : null}
      </h1>
      <p className="mt-6 max-w-[62ch] text-[16px] leading-relaxed text-muted-foreground sm:text-[17px]">{children}</p>
    </header>
  );
}
