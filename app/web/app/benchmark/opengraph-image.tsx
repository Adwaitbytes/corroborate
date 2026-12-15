import { cacheLife } from "next/cache";
import { ImageResponse } from "next/og";

import { benchmarkCardAlt, benchmarkOgFigures } from "@/components/og/benchmark-figures";
import { OG_COLORS, OG_SIZE, OgMark, SITE_HOST, laurelDataUrl, ogFonts, pngResponse } from "@/components/og/og-assets";
import { SUMMARY } from "@/lib/results";

const figures = benchmarkOgFigures(SUMMARY);

export const alt = benchmarkCardAlt(figures);
export const size = OG_SIZE;
export const contentType = "image/png";

const ART_WIDTH = 330;

function Score({ value, name, emphasis }: { value: string; name: string; emphasis: boolean }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <span
        style={{
          fontFamily: "Instrument Serif",
          fontSize: 92,
          lineHeight: 1,
          letterSpacing: "-0.02em",
          color: emphasis ? OG_COLORS.ultramarine : OG_COLORS.ink,
        }}
      >
        {value}
      </span>
      <span style={{ fontFamily: "Geist", fontSize: 22, fontWeight: 600, color: OG_COLORS.ink }}>{name}</span>
    </div>
  );
}

async function renderCard(): Promise<ArrayBuffer> {
  "use cache";
  cacheLife("max");
  const [fonts, laurel] = await Promise.all([ogFonts(), laurelDataUrl()]);
  const verdict = figures.significant ? "significant" : "not significant";
  const card = new ImageResponse(
    <div style={{ display: "flex", width: "100%", height: "100%", backgroundColor: OG_COLORS.parchment, color: OG_COLORS.ink }}>
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          width: OG_SIZE.width - ART_WIDTH,
          height: "100%",
          padding: "56px 64px",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <OgMark size={36} color={OG_COLORS.ultramarine} />
          <span style={{ fontFamily: "Instrument Serif", fontSize: 40 }}>Corroborate</span>
          <span
            style={{
              fontFamily: "Geist",
              fontSize: 16,
              fontWeight: 600,
              letterSpacing: "0.08em",
              color: OG_COLORS.muted,
              marginLeft: 12,
              marginTop: 6,
            }}
          >
            BENCHMARK
          </span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
          <div style={{ display: "flex", fontFamily: "Instrument Serif", fontSize: 64, lineHeight: 1, letterSpacing: "-0.02em" }}>
            The graph did not win.
          </div>
          <div style={{ display: "flex", gap: 64 }}>
            <Score value={figures.system.accuracy} name={figures.system.name} emphasis />
            <Score value={figures.baseline.accuracy} name={figures.baseline.name} emphasis={false} />
          </div>
          <div style={{ display: "flex", maxWidth: 740, fontFamily: "Geist", fontSize: 21, lineHeight: 1.4, color: OG_COLORS.muted }}>
            {`Accuracy on ${figures.questions} MedEvidence questions, mean of ${figures.runs} runs. Preregistered primary test, run 1: ${figures.delta} points (95% CI ${figures.ciLow} to ${figures.ciHigh}), p = ${figures.p}, ${verdict}.`}
          </div>
        </div>
        <div style={{ display: "flex", fontFamily: "Geist", fontSize: 20, fontWeight: 600, color: OG_COLORS.ultramarine }}>
          {`${SITE_HOST}/benchmark`}
        </div>
      </div>
      <div style={{ display: "flex", width: ART_WIDTH, height: "100%", overflow: "hidden", position: "relative" }}>
        <img
          src={laurel}
          alt=""
          width={OG_SIZE.width}
          height={OG_SIZE.height}
          style={{ position: "absolute", top: 0, left: ART_WIDTH - OG_SIZE.width + 90 }}
        />
      </div>
    </div>,
    { ...OG_SIZE, fonts },
  );
  return card.arrayBuffer();
}

export default async function BenchmarkOpenGraphImage() {
  return pngResponse(await renderCard());
}
