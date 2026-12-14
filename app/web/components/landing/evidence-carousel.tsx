"use client";

import { Pause, Play } from "lucide-react";
import Image, { type StaticImageData } from "next/image";
import { useState } from "react";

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


function Card({ study, index, copy = false }: { study: StudyCard; index: number; copy?: boolean }) {
  const chip = CHIP[study.role];
  return (
    <li
      aria-hidden={copy || undefined}
      inert={copy}
      className={`mr-5 w-[232px] shrink-0 snap-start sm:w-[260px] ${index % 2 === 1 ? "translate-y-6" : ""} ${copy ? "motion-reduce:hidden" : ""}`}
    >
      <article className="group relative transition-transform duration-[320ms] ease-(--ease-out-quart) hover:-translate-y-1.5 motion-reduce:hover:translate-y-0 aspect-[3/4] overflow-hidden bg-[#0b1a7a] text-[#f2e8d5] shadow-[0_30px_50px_-30px_rgba(11,26,122,0.7)]">
        <Image
          src={study.art}
          alt=""
          fill
          sizes="260px"
         
          className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.04]"
          style={{ objectPosition: study.focus }}
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#070b26] via-[#070b26]/55 to-transparent" />
        <div className="absolute inset-x-0 top-0 flex items-center justify-between p-3">
          <span className={`px-2 py-1 text-[12px] font-medium ${chip.className}`}>
            {chip.label}
          </span>
        </div>
        <div className="absolute inset-x-0 bottom-0 p-4">
          <p className="line-clamp-3 text-[13px] leading-snug text-[#f2e8d5]/95">&ldquo;{study.quote}&rdquo;</p>
          <p className="mt-3 flex justify-between text-[12px] font-medium text-[#f2e8d5]/70">
            <span>Study {study.id}</span>
            <span>{study.date}</span>
          </p>
        </div>
      </article>
    </li>
  );
}

export function EvidenceCarousel() {
  const [playing, setPlaying] = useState(true);

  return (
    <section aria-labelledby="evidence-heading" className="section-y pt-0!">
      <div className="reveal container-x flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <h2 id="evidence-heading" className="display max-w-[18ch] text-d2">
          The studies behind one answer
        </h2>
        <div className="flex items-end gap-6">
          <p className="max-w-[40ch] text-base text-muted-foreground">
            Retrieved for the drainage question. Three were cited; the rest were read and set aside.
          </p>
          <button
            type="button"
            onClick={() => setPlaying((value) => !value)}
            aria-pressed={!playing}
            aria-label={playing ? "Pause the moving study cards" : "Play the moving study cards"}
            className="inline-flex size-8 shrink-0 items-center justify-center rounded-full ring-1 ring-foreground/25 transition-colors hover:ring-foreground/60 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none motion-reduce:hidden"
          >
            {playing ? <Pause className="size-3.5" aria-hidden /> : <Play className="size-3.5" aria-hidden />}
          </button>
        </div>
      </div>
      <div
        tabIndex={0}
        role="region"
        aria-label="Studies retrieved for one answer"
        className="group/marquee mt-12 overflow-x-hidden pb-14 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring motion-reduce:snap-x motion-reduce:snap-mandatory motion-reduce:overflow-x-auto"
      >
        <ul
          data-playing={playing}
          className="flex w-max motion-reduce:px-(--gutter) [animation:marquee_90s_linear_infinite] will-change-transform group-focus-within/marquee:[animation-play-state:paused] group-hover/marquee:[animation-play-state:paused] data-[playing=false]:[animation-play-state:paused] motion-reduce:animate-none"
        >
          {STUDIES.map((study, index) => (
            <Card key={study.id} study={study} index={index} />
          ))}
          {STUDIES.map((study, index) => (
            <Card key={`${study.id}-loop`} study={study} index={index} copy />
          ))}
        </ul>
      </div>
    </section>
  );
}
