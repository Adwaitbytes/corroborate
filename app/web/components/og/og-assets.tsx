import { readFile } from "node:fs/promises";
import { join } from "node:path";

import type { ImageResponse } from "next/og";

/**
 * Social cards are read from disk, never fetched, and rendered once per deployment: crawlers that
 * time out on a slow image drop the preview, so each route serves cached PNG bytes.
 */

export const OG_SIZE = { width: 1200, height: 630 } as const;

export const OG_COLORS = {
  parchment: "#F2E8D5",
  card: "#F8F2E6",
  ink: "#0E1440",
  ultramarine: "#1E3BD6",
  deep: "#0B1A7A",
  muted: "#4A5078",
  border: "#DCCFB4",
  tint: "#C9C2E0",
} as const;

export const SITE_HOST = "corroborate.vercel.app";

type OgFonts = NonNullable<NonNullable<ConstructorParameters<typeof ImageResponse>[1]>["fonts"]>;

function asset(name: string): Promise<Buffer> {
  return readFile(join(process.cwd(), "assets/og", name));
}

export async function ogFonts(): Promise<OgFonts> {
  const [serif, sans, sansSemibold] = await Promise.all([
    asset("InstrumentSerif-Regular.ttf"),
    asset("Geist-Regular.ttf"),
    asset("Geist-SemiBold.ttf"),
  ]);
  return [
    { name: "Instrument Serif", data: serif, weight: 400, style: "normal" },
    { name: "Geist", data: sans, weight: 400, style: "normal" },
    { name: "Geist", data: sansSemibold, weight: 600, style: "normal" },
  ];
}

/** The hero's halftone laurel bust, cropped to 1200×630. Satori cannot decode webp, so this is a JPEG copy. */
export async function laurelDataUrl(): Promise<string> {
  return `data:image/jpeg;base64,${(await asset("laurel.jpg")).toString("base64")}`;
}

/** The site mark (components/mark.tsx) as plain SVG for Satori. */
export function OgMark({ size, color }: { size: number; color: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20">
      <path d="M3 4.5 10 14M17 4.5 10 14" stroke={color} strokeWidth="1.6" strokeLinecap="round" fill="none" />
      <circle cx="3" cy="4.5" r="1.9" fill={color} />
      <circle cx="17" cy="4.5" r="1.9" fill={color} />
      <circle cx="10" cy="15.5" r="2.6" fill="none" stroke={color} strokeWidth="1.6" />
    </svg>
  );
}

export function pngResponse(png: ArrayBuffer): Response {
  return new Response(png, {
    headers: {
      "Content-Type": "image/png",
      "Cache-Control": "public, max-age=3600, s-maxage=86400, stale-while-revalidate=604800",
    },
  });
}
