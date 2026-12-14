const TALLY = [
  { label: "Higher", count: 1 },
  { label: "Lower", count: 0 },
  { label: "No difference", count: 0 },
  { label: "Uncertain", count: 0 },
  { label: "Not reported", count: 15 },
] as const;

const TIMELINE = [
  { year: 1997, id: "9190979", effect: "higher" },
  { year: 2002, id: "12214830", effect: "cited" },
  { year: 2007, id: "17466514", effect: "cited" },
] as const;

const cardClass =
  "relative mt-6 flex-1 overflow-hidden rounded-[10px] border border-[#1e2654] bg-[#0e1440] p-5 text-[#efe4cc] shadow-[0_24px_48px_-28px_rgba(11,26,122,0.55)] sm:p-6";
const label = "font-mono text-[10px] tracking-[0.14em] text-[#efe4cc]/50 uppercase";

// Values in every card come from the same live API answer as the card above (MedEvidence question 0).
export function Features() {
  return (
    <section aria-labelledby="features-heading" className="mx-auto max-w-[1240px] px-5 pt-28 sm:px-8 sm:pt-40">
      <div className="reveal max-w-3xl">
        <p className="eyebrow">What you get back</p>
        <h2 id="features-heading" className="display mt-5 text-[2.6rem] sm:text-[4rem]">
          An answer with its receipts, <span className="tail">every time.</span>
        </h2>
      </div>
      <div className="mt-14 grid gap-12 md:grid-cols-3 md:gap-6">
        <article className="reveal flex flex-col">
          <h3 className="text-[18px] font-medium tracking-[-0.01em]">A verdict, or a refusal</h3>
          <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
            Higher, lower, no difference or uncertain effect. When the graph holds nothing on the claim, the answer is
            insufficient data.
          </p>
          <div className={cardClass} aria-hidden>
            <p className={label}>Verdict</p>
            <p className="mt-3 font-display text-[2rem] leading-none">Uncertain effect</p>
            <p className="mt-3 text-[12.5px] leading-relaxed text-[#efe4cc]/65">
              Three randomized trials conflict on direction; the non-significant results are imprecise.
            </p>
            <div className="mt-5 flex flex-wrap gap-1.5">
              {["Higher", "Lower", "No difference", "Uncertain", "Insufficient data"].map((v) => (
                <span
                  key={v}
                  className={`rounded-full border px-2.5 py-1 font-mono text-[10px] tracking-[0.06em] uppercase ${v === "Uncertain" ? "border-[#8fa2ff] bg-[#8fa2ff]/15 text-[#c3ccff]" : "border-[#efe4cc]/12 text-[#efe4cc]/45"}`}
                >
                  {v}
                </span>
              ))}
            </div>
          </div>
        </article>

        <article className="reveal flex flex-col [transition-delay:80ms]">
          <h3 className="text-[18px] font-medium tracking-[-0.01em]">Every study accounted for</h3>
          <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
            A tally of what each retrieved study says on the outcome, including the ones that say nothing.
          </p>
          <div className={cardClass} aria-hidden>
            <div className="flex items-baseline justify-between">
              <p className={label}>Tally</p>
              <p className="font-mono text-[11px] text-[#efe4cc]/55">16 studies</p>
            </div>
            <ul className="mt-4 space-y-2.5">
              {TALLY.map((row) => (
                <li key={row.label} className="grid grid-cols-[6.5rem_1fr_1.5rem] items-center gap-3 text-[12px]">
                  <span className="text-[#efe4cc]/75">{row.label}</span>
                  <span className="h-1.5 overflow-hidden rounded-full bg-[#efe4cc]/8">
                    <span
                      className="block h-full rounded-full bg-[#8fa2ff]"
                      style={{ width: `${(row.count / 16) * 100}%`, opacity: row.label === "Not reported" ? 0.45 : 1 }}
                    />
                  </span>
                  <span className="text-right font-mono tabular-nums text-[#efe4cc]/65">{row.count}</span>
                </li>
              ))}
            </ul>
          </div>
        </article>

        <article className="reveal flex flex-col [transition-delay:160ms]">
          <h3 className="text-[18px] font-medium tracking-[-0.01em]">Dated, so you know what was known</h3>
          <p className="mt-2 text-[14.5px] leading-relaxed text-muted-foreground">
            Each study carries its publication date. Ask as of a past date and later trials drop out.
          </p>
          <div className={cardClass} aria-hidden>
            <p className={label}>Timeline · cited studies</p>
            <div className="relative mt-10 mb-2">
              <div className="absolute inset-x-0 top-[5px] h-px bg-[#efe4cc]/20" />
              <ol className="relative flex justify-between">
                {TIMELINE.map((point) => (
                  <li key={point.id} className="flex flex-col items-center gap-2">
                    <span
                      className={`size-[11px] rounded-full border border-[#8fa2ff] ${point.effect === "higher" ? "bg-[#8fa2ff]" : "bg-[#0e1440]"}`}
                    />
                    <span className="font-display text-[1.5rem] leading-none">{point.year}</span>
                    <span className="font-mono text-[10px] text-[#efe4cc]/50">{point.id}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </article>
      </div>
    </section>
  );
}
