import type { Metadata } from "next";

import { PageIntro } from "@/components/page-intro";
import { ParityPanel } from "@/components/parity-panel";

export const metadata: Metadata = { title: "Parity" };

export default function ParityPage() {
  return (
    <div className="mx-auto max-w-3xl px-5 pt-14 pb-24 sm:px-8 sm:pt-20">
      <PageIntro title="Parity">
        Is this deployment the system that was benchmarked? The API replays all 284 benchmark questions through the live
        graph retriever and compares the retrieved studies and verdicts with the committed results file.
      </PageIntro>
      <div className="mt-10">
        <ParityPanel />
      </div>
    </div>
  );
}
