import { SUMMARY, type Summary } from "./results";

/**
 * Unit economics from docs/GTM.md, section 8. Token counts come from the scored run, prices from
 * `bench/src/bench/pricing.py`; `gtm.test.ts` checks every figure below against the table GTM.md prints.
 */

export type TokenPrice = { model: string; inputPerMtok: number; outputPerMtok: number };

export const READER_PRICE: TokenPrice = { model: "claude-haiku-5-5", inputPerMtok: 0.1, outputPerMtok: 0.5 };
export const STRONGER_READER_PRICE: TokenPrice = { model: "claude-sonnet-5-5", inputPerMtok: 2, outputPerMtok: 10 };

export const MEASURED_ARM = "hydragraph";

/** ESTIMATE from GTM.md: 1 s of CPU and 3 s in flight on a 4 GB Vercel Container Runtime instance. */
export const INFRA_PER_CHECK_USD = 0.0001;

/** ESTIMATE from GTM.md: a promotional claim needs one to three comparisons. */
export const COMPARISONS_PER_CLAIM = { low: 1, high: 3 } as const;

export type ReaderTokens = { input: number; output: number };

export function readerTokens(summary: Summary = SUMMARY, arm: string = MEASURED_ARM): ReaderTokens {
  const row = summary.arms[arm];
  const input = row?.input_tokens_per_question.mean;
  const output = row?.output_tokens_per_question.mean;
  if (input == null || output == null) throw new Error(`No token means for arm ${arm} in the results summary`);
  return { input, output };
}

export function readerCostUsd(tokens: ReaderTokens, price: TokenPrice): number {
  return (tokens.input * price.inputPerMtok + tokens.output * price.outputPerMtok) / 1e6;
}

/** Rounded the way GTM.md rounds: reader cost to $0.0001 before adding the infrastructure estimate. */
export function costPerClaimUsd(readerUsd: number, comparisons: number): number {
  return comparisons * (Math.round(readerUsd * 1e4) / 1e4 + INFRA_PER_CHECK_USD);
}

export function grossMargin(pricePerClaim: number, costPerClaim: number): number {
  return (pricePerClaim - costPerClaim) / pricePerClaim;
}

export type PricePoint = { label: string; price: number; basis: string };

export const PRICE_POINTS: readonly PricePoint[] = [
  { label: "Overage", price: 3, basis: "after 10,000 checks" },
  { label: "Team at full use", price: 2.5, basis: "$25,000 / 10,000" },
  { label: "Researcher at full use", price: 0.49, basis: "$49 / 100" },
];

export type CostScenario = { label: string; cost: number; estimate: boolean };

export function costScenarios(tokens: ReaderTokens = readerTokens()): CostScenario[] {
  const haiku = readerCostUsd(tokens, READER_PRICE);
  const stronger = readerCostUsd(tokens, STRONGER_READER_PRICE);
  return [
    { label: "Haiku, 1 comparison", cost: costPerClaimUsd(haiku, COMPARISONS_PER_CLAIM.low), estimate: false },
    { label: "Haiku, 3 comparisons", cost: costPerClaimUsd(haiku, COMPARISONS_PER_CLAIM.high), estimate: false },
    // GTM.md prices the stronger reader without the infrastructure line and to three decimals.
    {
      label: "Sonnet-rate, 3 comparisons",
      cost: Math.round(stronger * COMPARISONS_PER_CLAIM.high * 1e3) / 1e3,
      estimate: true,
    },
  ];
}

/** Sub-cent costs to $0.0001, larger ones to $0.001, as GTM.md prints them. */
export function formatCostUsd(usd: number): string {
  return `$${usd.toFixed(usd < 0.01 ? 4 : 3)}`;
}

export function formatMarginPct(margin: number): string {
  return `${(margin * 100).toFixed(1)}%`;
}
