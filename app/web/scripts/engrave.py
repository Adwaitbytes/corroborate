"""Turn a greyscale source into line-engraving art in the site's ultramarine and parchment.

Usage: python app/web/scripts/engrave.py SOURCE OUT_DIR NAME [WIDTH] [HEIGHT]

Writes NAME.webp (ultramarine ink on parchment) and NAME-dark.webp (parchment ink on deep ink).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

PARCHMENT = np.array([242, 232, 213], dtype=np.float32)
ULTRAMARINE = np.array([30, 59, 214], dtype=np.float32)
PARCHMENT_DARK = np.array([239, 228, 204], dtype=np.float32)
INK = np.array([7, 11, 38], dtype=np.float32)
SUPERSAMPLE = 2
PERIOD = 6.0


def engrave_mask(gray: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Ink coverage in [0, 1]: wavy horizontal lines whose weight follows darkness."""
    w, h = size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE
    src = ImageOps.fit(gray, (w, h), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(1.5 * SUPERSAMPLE))
    src = ImageOps.autocontrast(src, cutoff=1)
    lum = np.asarray(src, dtype=np.float32) / 255.0
    # Lift the highlights to bare paper so the art meets the page background without an edge.
    lum = np.clip((lum - 0.12) / 0.62, 0.0, 1.0)
    darkness = np.clip(1.0 - lum, 0.0, 1.0) ** 1.5
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    period = PERIOD * SUPERSAMPLE
    # The line bends with the tone, which reads as a burin following form rather than a flat screen.
    wave = 2.2 * SUPERSAMPLE * np.sin(xs / (37.0 * SUPERSAMPLE)) + 3.0 * SUPERSAMPLE * darkness
    phase = np.mod(ys + wave, period)
    distance = np.abs(phase - period / 2.0)
    half_width = 0.5 * period * darkness * 0.95
    coverage = np.clip(half_width - distance + 0.5, 0.0, 1.0)
    mask = Image.fromarray((coverage * 255).astype(np.uint8), "L")
    return mask.resize(size, Image.Resampling.LANCZOS)


def colourise(mask: Image.Image, ink: np.ndarray, paper: np.ndarray) -> Image.Image:
    a = np.asarray(mask, dtype=np.float32)[..., None] / 255.0
    rgb = paper * (1.0 - a) + ink * a
    return Image.fromarray(rgb.astype(np.uint8), "RGB")


def main() -> None:
    if len(sys.argv) not in (4, 6):
        raise SystemExit(__doc__)
    source, out, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    size = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) == 6 else (2400, 900)
    gray = ImageOps.grayscale(Image.open(source))
    mask = engrave_mask(gray, size)
    out.mkdir(parents=True, exist_ok=True)
    colourise(mask, ULTRAMARINE, PARCHMENT).save(out / f"{name}.webp", quality=80, method=6)
    colourise(mask, PARCHMENT_DARK, INK).save(out / f"{name}-dark.webp", quality=80, method=6)


if __name__ == "__main__":
    main()
