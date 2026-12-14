import type { Metadata } from "next";

export const SITE_URL = "https://corroborate.vercel.app";
const SITE_NAME = "Corroborate";

/**
 * A child segment's `openGraph` replaces the parent's rather than merging with it, so every page
 * restates the shared Open Graph fields and names its card: an explicit `images` field also
 * hides any opengraph-image file in the segment, so a page with its own card passes `card`.
 */
const SITE_CARD_ALT = "Corroborate: every clinical claim, traced to the trial behind it.";

type Card = { segment: "" | `/${string}`; alt: string };

export function pageMetadata({
  title,
  description,
  path,
  card = { segment: "", alt: SITE_CARD_ALT },
}: {
  title?: string;
  description: string;
  path: `/${string}`;
  card?: Card;
}): Metadata {
  const image = { width: 1200, height: 630, alt: card.alt };
  const ogTitle = title ? `${title} · ${SITE_NAME}` : SITE_NAME;
  return {
    ...(title ? { title } : {}),
    description,
    alternates: { canonical: path },
    openGraph: { type: "website", siteName: SITE_NAME, locale: "en_GB", url: path, title: ogTitle, description, images: [{ ...image, url: `${card.segment}/opengraph-image` }] },
    twitter: { card: "summary_large_image", title: ogTitle, description, images: [{ ...image, url: `${card.segment}/twitter-image` }] },
  };
}
