import { ClaimChecker } from "@/components/checker/claim-checker";

export default function HomePage() {
  return (
    <div className="mx-auto max-w-3xl px-5 pt-14 pb-24 sm:px-8 sm:pt-20">
      <h1 className="max-w-[22ch] text-[2.25rem] leading-[1.1] font-semibold tracking-[-0.03em] text-balance sm:text-[2.75rem]">
        Check a clinical claim against the trials behind it.
      </h1>
      <p className="mt-4 max-w-[60ch] text-[16px] leading-relaxed text-muted-foreground sm:text-[17px]">
        Corroborate walks an evidence graph of 329 randomised studies. Each verdict shows the studies, verbatim quotes and
        publication dates it rests on, and it abstains when the evidence isn&apos;t there.
      </p>
      <div className="mt-10">
        <ClaimChecker />
      </div>
    </div>
  );
}
