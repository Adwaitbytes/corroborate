import { cacheLife } from "next/cache";
import { ImageResponse } from "next/og";

import { OG_COLORS, OG_SIZE, OgMark, SITE_HOST, laurelDataUrl, ogFonts, pngResponse } from "@/components/og/og-assets";

export const alt = "Corroborate: every clinical claim, traced to the trial behind it.";
export const size = OG_SIZE;
export const contentType = "image/png";

async function renderCard(): Promise<ArrayBuffer> {
  "use cache";
  cacheLife("max");
  const [fonts, laurel] = await Promise.all([ogFonts(), laurelDataUrl()]);
  const card = new ImageResponse(
    <div style={{ display: "flex", width: "100%", height: "100%", position: "relative", backgroundColor: OG_COLORS.deep }}>
      <img src={laurel} alt="" width={OG_SIZE.width} height={OG_SIZE.height} style={{ position: "absolute", top: 0, left: 0 }} />
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "100%",
          backgroundImage: "linear-gradient(90deg, rgba(11,26,122,0.92) 0%, rgba(11,26,122,0.72) 42%, rgba(11,26,122,0) 70%)",
        }}
      />
      <div
        style={{
          position: "relative",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          width: "100%",
          height: "100%",
          padding: "64px 72px",
          color: OG_COLORS.parchment,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <OgMark size={56} color={OG_COLORS.parchment} />
          <span style={{ fontFamily: "Instrument Serif", fontSize: 64, letterSpacing: "-0.01em" }}>Corroborate</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
          <div
            style={{
              display: "flex",
              maxWidth: 640,
              fontFamily: "Instrument Serif",
              fontSize: 72,
              lineHeight: 1.02,
              letterSpacing: "-0.02em",
            }}
          >
            Every clinical claim, traced to the trial behind it.
          </div>
          <div style={{ display: "flex", fontFamily: "Geist", fontSize: 24, fontWeight: 600, color: OG_COLORS.tint }}>
            {SITE_HOST}
          </div>
        </div>
      </div>
    </div>,
    { ...OG_SIZE, fonts },
  );
  return card.arrayBuffer();
}

export default async function OpenGraphImage() {
  return pngResponse(await renderCard());
}
