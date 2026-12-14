import type { Metadata } from "next";

import { ClaimChecker } from "@/components/checker/claim-checker";
import { PageIntro } from "@/components/page-intro";

export const metadata: Metadata = { title: "Check a claim" };

export default function CheckPage() {
  return (
    <>
      <PageIntro eyebrow="Check a claim · 329 studies" title="Check a clinical claim against the trials behind it">
        Corroborate walks an evidence graph of 329 clinical studies. Each verdict shows the studies, verbatim quotes and
        publication dates it rests on, and it abstains when the evidence isn&apos;t there.
      </PageIntro>
      <div className="container-x pt-12 pb-28 sm:pt-16">
        <ClaimChecker />
      </div>
    </>
  );
}
