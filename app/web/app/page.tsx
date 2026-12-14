import { BuiltInTheOpen } from "@/components/landing/built-in-the-open";
import { EvidenceCarousel } from "@/components/landing/evidence-carousel";
import { Features } from "@/components/landing/features";
import { ForTeams } from "@/components/landing/for-teams";
import { Hero } from "@/components/landing/hero";
import { HonestResult } from "@/components/landing/honest-result";
import { HowItWorks } from "@/components/landing/how-it-works";
import { ProofBand } from "@/components/landing/proof-band";
import { RevealRoot } from "@/components/landing/reveal-root";

export default function LandingPage() {
  return (
    <>
      <RevealRoot />
      <Hero />
      <ProofBand />
      <EvidenceCarousel />
      <HowItWorks />
      <Features />
      <HonestResult />
      <ForTeams />
      <BuiltInTheOpen />
    </>
  );
}
