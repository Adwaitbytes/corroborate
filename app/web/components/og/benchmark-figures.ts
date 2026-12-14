import { type Summary, armMeta, formatP, primaryComparison, signed } from "../../lib/results";

export type BenchmarkOgFigures = {
  system: { name: string; accuracy: string };
  baseline: { name: string; accuracy: string };
  runs: number;
  questions: number;
  /** Preregistered primary test, in percentage points, e.g. "−3.2". */
  delta: string;
  ciLow: string;
  ciHigh: string;
  p: string;
  significant: boolean;
};

const ALPHA = 0.05;

/** Every figure on the /benchmark social card, read from summary.json so none is typed by hand. */
export function benchmarkOgFigures(summary: Summary): BenchmarkOgFigures {
  const primary = primaryComparison(summary);
  const system = summary.arms[primary.arm];
  const baseline = summary.arms[primary.baseline];
  if (!system || !baseline || system.accuracy.mean === null || baseline.accuracy.mean === null) {
    throw new Error("summary.json lacks mean accuracy for the primary comparison");
  }
  return {
    system: { name: armMeta(primary.arm).name, accuracy: system.accuracy.mean.toFixed(3) },
    baseline: { name: armMeta(primary.baseline).name, accuracy: baseline.accuracy.mean.toFixed(3) },
    runs: Math.min(system.runs, baseline.runs),
    questions: primary.n,
    delta: signed(primary.delta * 100, 1),
    ciLow: signed(primary.ci_low * 100, 1),
    ciHigh: signed(primary.ci_high * 100, 1),
    p: formatP(primary.p_value),
    significant: primary.p_value < ALPHA,
  };
}

export function benchmarkCardAlt(figures: BenchmarkOgFigures): string {
  return `Corroborate benchmark: ${figures.system.name} ${figures.system.accuracy} against ${figures.baseline.name} ${figures.baseline.accuracy} on ${figures.questions} MedEvidence questions.`;
}
