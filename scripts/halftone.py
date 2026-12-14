"""Turn a public bust photograph into the site's ultramarine-and-parchment halftone art.

Usage: python scripts/halftone.py SOURCE.jpg OUT_DIR

Source used on the site: "Term of an unknown Greek", bust of Hippocrates?,
Wellcome Collection M0015717, CC BY 4.0 (see app/web/public/CREDITS.md).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

DEEP = (11, 26, 122)
ULTRAMARINE = (30, 59, 214)
PARCHMENT = (242, 232, 213)
SUPERSAMPLE = 3


def duotone(gray: Image.Image, white: tuple[int, int, int] = ULTRAMARINE) -> Image.Image:
    return ImageOps.colorize(gray, black=DEEP, white=white, mid=ULTRAMARINE)


def halftone(gray: Image.Image, cell: int, angle: float = 45.0, gamma: float = 1.35) -> Image.Image:
    """Parchment dots on a duotone ground; dot area follows luminance."""
    w, h = gray.size
    big = Image.new("RGB", (w * SUPERSAMPLE, h * SUPERSAMPLE))
    big.paste(duotone(gray).resize(big.size, Image.Resampling.BICUBIC))
    draw = ImageDraw.Draw(big)
    px = gray.load()
    assert px is not None
    rad = math.radians(angle)
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    diag = int(math.hypot(w, h)) + cell
    for gy in range(-diag, diag, cell):
        for gx in range(-diag, diag, cell):
            x = gx * cos_a - gy * sin_a + w / 2
            y = gx * sin_a + gy * cos_a + h / 2
            if not (0 <= x < w and 0 <= y < h):
                continue
            lum = (px[int(x), int(y)] / 255.0) ** gamma
            r = cell * 0.62 * math.sqrt(lum) * SUPERSAMPLE
            if r < 0.35 * SUPERSAMPLE:
                continue
            cx, cy = x * SUPERSAMPLE, y * SUPERSAMPLE
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=PARCHMENT)
    dots = big.resize((w, h), Image.Resampling.LANCZOS)
    # A continuous-tone duotone under the screen keeps the face legible at small dot sizes.
    return Image.blend(duotone(gray, white=PARCHMENT), dots, 0.6)


def tone(gray: Image.Image) -> Image.Image:
    # The source is a photograph of a printed plate: blurring removes its own screen
    # (which would beat against ours as moire), and the floor crushes the grey backdrop.
    gray = gray.filter(ImageFilter.GaussianBlur(2.2))
    gray = ImageOps.autocontrast(gray, cutoff=1)
    return gray.point(lambda v: 0 if v < 70 else min(255, int((v - 70) * 255 / 175)))


def prepare(src: Image.Image, box: tuple[float, float, float, float], size: tuple[int, int]) -> Image.Image:
    gray = ImageOps.grayscale(src)
    w, h = gray.size
    crop = gray.crop((int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)))
    crop = ImageOps.fit(crop, size, Image.Resampling.LANCZOS)
    return tone(crop)


def wide(src: Image.Image, size: tuple[int, int]) -> Image.Image:
    """The bust placed right of centre on a dark ground, for the footer."""
    w, h = size
    gray = ImageOps.grayscale(src)
    sw, sh = gray.size
    head = tone(gray).crop((0, int(sh * 0.02), sw, int(sh * 0.78)))
    scale = (h * 1.05) / head.height
    head = head.resize((int(head.width * scale), int(head.height * scale)), Image.Resampling.LANCZOS)
    canvas = Image.new("L", size, 0)
    canvas.paste(head, (int(w * 0.62) - head.width // 2, int(h * 0.02)))
    return canvas


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src = Image.open(sys.argv[1]).convert("RGB")
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    hero = halftone(prepare(src, (0.0, 0.0, 1.0, 0.82), (1200, 1440)), cell=5)
    hero.save(out / "hippocrates-halftone.webp", quality=82, method=6)
    footer = halftone(wide(src, (2400, 1000)), cell=6)
    footer.save(out / "hippocrates-footer.webp", quality=80, method=6)


if __name__ == "__main__":
    main()
