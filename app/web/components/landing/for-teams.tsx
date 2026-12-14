import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { arrowNudge, linkButton } from "./link-button";

// Buyer and job from docs/GTM.md; cost from results/summary.json.
export function ForTeams() {
  return (
    <section aria-labelledby="teams-heading" className="container-x section-y">
      <div className="reveal grid gap-10 lg:grid-cols-[1fr_1.1fr] lg:items-end lg:gap-20">
        <div>
          <p className="eyebrow">For teams</p>
          <h2 id="teams-heading" className="display mt-5 max-w-[14ch] text-d2">
            Built for medical review teams
          </h2>
        </div>
        <div>
          <p className="max-w-[56ch] text-lg text-muted-foreground">
            Medical reviewers in pharma promotional review (MLR) and the medical-communications agencies that build
            reference packs have one job: substantiate every claim with a reference. Corroborate puts the verbatim
            quote and publication date beside each claim, abstains when the evidence is missing, and costs about
            $0.002 per check.
          </p>
          <Link href="/for-teams" className={`${linkButton({ tone: "primary" })} mt-8 max-sm:h-12 max-sm:w-full`}>
            See how teams would use it
            <ArrowRight className={arrowNudge} aria-hidden />
          </Link>
        </div>
      </div>
    </section>
  );
}
