"""Recolour the footer etching to the site tokens, light and dark.

Usage: python app/web/scripts/recolour_footer.py SOURCE OUT_DIR

The source is already an ink etching on cream, so this only remaps tone:
light is ultramarine lines on parchment, dark is parchment lines on ink.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

ULTRAMARINE = (30, 59, 214)
PARCHMENT = (242, 232, 213)
INK = (14, 20, 64)
WIDTH = 2400
QUALITY = 85
# Grey level at and above which a pixel is paper; snapping it flat lets the sky meet the page with no seam.
PAPER_FLOOR = 214


def line_tone(source: Image.Image) -> Image.Image:
    # A sub-pixel blur removes the generator's grain, which costs bytes without adding line detail.
    gray = ImageOps.grayscale(source).filter(ImageFilter.GaussianBlur(0.4))
    gray = ImageOps.autocontrast(gray, cutoff=0.2)
    gray = gray.point(lambda v: 255 if v >= PAPER_FLOOR else round(v * 255 / PAPER_FLOOR))
    if gray.width != WIDTH:
        gray = gray.resize((WIDTH, round(gray.height * WIDTH / gray.width)), Image.Resampling.LANCZOS)
    return gray


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    tone = line_tone(Image.open(source))
    ImageOps.colorize(tone, black=ULTRAMARINE, white=PARCHMENT).save(
        out / "footer-dune.webp", quality=QUALITY, method=6
    )
    ImageOps.colorize(ImageOps.invert(tone), black=INK, white=PARCHMENT).save(
        out / "footer-dune-dark.webp", quality=QUALITY, method=6
    )


if __name__ == "__main__":
    main()
