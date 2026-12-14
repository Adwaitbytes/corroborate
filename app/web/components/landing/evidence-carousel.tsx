"use client";

import Image, { type StaticImageData } from "next/image";
import { useEffect, useRef } from "react";

import caryatids from "@/public/caryatids.webp";
import laurel from "@/public/hero-laurel.webp";
import bust from "@/public/hippocrates-halftone.webp";
import ruins from "@/public/ruins.webp";

type Role = "higher" | "cited" | "retrieved";

type StudyCard = {
  id: string;
  date: string;
  quote: string;
  role: Role;
  art: StaticImageData;
  focus: string;
};

// Studies from the live API answer to MedEvidence question 0 (retroperitoneal drainage), quotes verbatim.
const STUDIES: StudyCard[] = [
  {
    id: "9190979",
    date: "1997-06-01",
    quote:
      "One hundred thirty-seven consecutive patients undergoing systematic lymphadenectomy for gynecologic malignancies were randomized to receive (Group A, 68) or not (Group B, 69) retroperitoneal drainage.",
    role: "higher",
    art: bust,
    focus: "50% 22%",
  },
  {
    id: "9776150",
    date: "1998-10-17",
    quote:
      "We demonstrated a trend toward fewer overall infections and significantly fewer severe infections in patients given prophylactic antibiotics, which translated into a decrease in the cost of treatment for infectious complications.",
    role: "retrieved",
    art: caryatids,
    focus: "8% 40%",
  },
  {
    id: "12214830",
    date: "2002-09-07",
    quote:
      "To evaluate the postoperative morbidity and lymphocyst formation in invasive cervical cancer patients undergoing radical hysterectomy and pelvic lymphadenectomy (RHPL) with no drainage and no peritonization compared with retroperitoneal drainage and peritonization.",
    role: "cited",
    art: laurel,
    focus: "74% 30%",
  },
  {
    id: "10841872",
    date: "2000-06-08",
    quote:
      "The probability of survival without liver transplantation was 69 percent at one year and 58 percent at two years in the shunt group, as compared with 52 percent and 32 percent in the paracentesis group (P=0.11 for the overall comparison, by the log-rank test).",
    role: "retrieved",
    art: ruins,
    focus: "72% 70%",
  },
  {
    id: "17466514",
    date: "2007-05-01",
    quote:
      "Drainage, following radical hysterectomy and pelvic lymph node dissection to prevent postoperative lymphocyst formation and surgical morbidity, is controversial.",
    role: "cited",
    art: bust,
    focus: "30% 70%",
  },
  {
    id: "16009687",
    date: "2005-07-13",
    quote:
      "RFTA was superior to PEI and PAI with respect to local recurrence, overall survival, and cancer free survival rates, but RFTA also caused more major complications.",
    role: "retrieved",
    art: caryatids,
    focus: "30% 40%",
  },
  {
    id: "22710266",
    date: "2012-06-20",
    quote:
      "No significant differences between the groups were found for overall, major, minor, cardiopulmonary, or tissue-healing complications (P-values: 0.79; 0.45; 0.36; 0.37; 0.76).",
    role: "retrieved",
    art: laurel,
    focus: "90% 20%",
  },
];

const CHIP: Record<Role, { label: string; className: string }> = {
  higher: { label: "Cited · Higher", className: "bg-[#f2e8d5] text-[#0e1440]" },
  cited: { label: "Cited · No direction", className: "bg-[#f2e8d5]/90 text-[#0e1440]" },
  retrieved: { label: "Retrieved · Not cited", className: "border border-[#f2e8d5]/40 bg-[#070b26]/55 text-[#f2e8d5]" },
};

// Alternating heights give the staggered row its rhythm.
const STAGGER = ["mt-10", "mt-4", "mt-0", "mt-6", "mt-12", "mt-2", "mt-8"] as const;
const DRIFT_PX_PER_FRAME = 0.35;

function Card({ study, index, copy = false }: { study: StudyCard; index: number; copy?: boolean }) {
  const chip = CHIP[study.role];
  return (
    <li aria-hidden={copy || undefined} inert={copy} className={`w-[232px] shrink-0 sm:w-[260px] ${STAGGER[index % STAGGER.length]}`}>
      <article className="group relative aspect-[3/4] overflow-hidden bg-[#0b1a7a] text-[#f2e8d5] shadow-[0_30px_50px_-30px_rgba(11,26,122,0.7)]">
        <Image
          src={study.art}
          alt=""
          fill
          sizes="260px"
          quality={60}
          className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.04]"
          style={{ objectPosition: study.focus }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#070b26] via-[#070b26]/55 to-transparent" />
        <div className="absolute inset-x-0 top-0 flex items-center justify-between p-3">
          <span className={`px-2 py-1 font-mono text-[9.5px] tracking-[0.1em] uppercase ${chip.className}`}>
            {chip.label}
          </span>
        </div>
        <div className="absolute inset-x-0 bottom-0 p-4">
          <p className="line-clamp-3 text-[13px] leading-snug text-[#f2e8d5]/95">&ldquo;{study.quote}&rdquo;</p>
          <p className="mt-3 flex justify-between font-mono text-[10.5px] tracking-[0.08em] text-[#f2e8d5]/70">
            <span>Study {study.id}</span>
            <span>{study.date}</span>
          </p>
        </div>
      </article>
    </li>
  );
}

export function EvidenceCarousel() {
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scroller.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let paused = false;
    let frame = 0;
    let offset = el.scrollLeft;
    const pause = () => {
      paused = true;
    };
    const resume = () => {
      paused = false;
      offset = el.scrollLeft;
    };
    const tick = () => {
      if (!paused) {
        const half = el.scrollWidth / 2;
        offset += DRIFT_PX_PER_FRAME;
        if (offset >= half) offset -= half;
        el.scrollLeft = offset;
      }
      frame = requestAnimationFrame(tick);
    };
    el.addEventListener("pointerenter", pause);
    el.addEventListener("pointerleave", resume);
    el.addEventListener("focusin", pause);
    el.addEventListener("focusout", resume);
    el.addEventListener("touchstart", pause, { passive: true });
    frame = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(frame);
      el.removeEventListener("pointerenter", pause);
      el.removeEventListener("pointerleave", resume);
      el.removeEventListener("focusin", pause);
      el.removeEventListener("focusout", resume);
      el.removeEventListener("touchstart", pause);
    };
  }, []);

  return (
    <section aria-labelledby="evidence-heading" className="pt-24 sm:pt-32">
      <div className="reveal mx-auto flex max-w-[1240px] flex-col gap-4 px-5 sm:flex-row sm:items-end sm:justify-between sm:px-8">
        <div>
          <p className="eyebrow">One real answer, study by study</p>
          <h2 id="evidence-heading" className="display mt-5 max-w-[18ch] text-[2.6rem] sm:text-[3.6rem]">
            Every card is a trial, <span className="tail">quoted as published.</span>
          </h2>
        </div>
        <p className="max-w-[40ch] text-[15px] leading-relaxed text-muted-foreground">
          The studies retrieved for the drainage question. Three were cited; the rest were read and set aside.
        </p>
      </div>
      <div
        ref={scroller}
        tabIndex={0}
        role="region"
        aria-label="Retrieved studies, scroll horizontally"
        className="mt-10 overflow-x-auto [scrollbar-width:none] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring [&::-webkit-scrollbar]:hidden"
      >
        <ul className="flex w-max gap-5 px-5 pb-16 sm:px-8">
          {STUDIES.map((study, index) => (
            <Card key={study.id} study={study} index={index} />
          ))}
          {/* A second, hidden copy lets the drift loop without a visible seam. */}
          {STUDIES.map((study, index) => (
            <Card key={`${study.id}-loop`} study={study} index={index} copy />
          ))}
        </ul>
      </div>
    </section>
  );
}
