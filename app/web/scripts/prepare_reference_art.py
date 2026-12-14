"""Recolour and size the designer-supplied reference art for the site.

Usage: python app/web/scripts/prepare_reference_art.py REFS_DIR OUT_DIR

Inputs (see public/CREDITS.md): halftone-1/3/6.jpg by @alimdesigner_.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageOps

PARCHMENT = (242, 232, 213)
ULTRAMARINE = (30, 59, 214)
DEEP = (11, 26, 122)


def save(im: Image.Image, path: Path, width: int, quality: int = 80) -> None:
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.Resampling.LANCZOS)
    im.save(path, quality=quality, method=6)


def duotone(
    src: Image.Image,
    dark: tuple[int, int, int],
    light: tuple[int, int, int],
    mid: tuple[int, int, int] | None = None,
) -> Image.Image:
    gray = ImageOps.autocontrast(ImageOps.grayscale(src), cutoff=0.5)
    return ImageOps.colorize(gray, black=dark, white=light, mid=mid) if mid else ImageOps.colorize(gray, dark, light)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    refs, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    # Already ultramarine and parchment: only sized.
    save(Image.open(refs / "halftone-1.jpg").convert("RGB"), out / "hero-laurel.webp", 2048, 82)

    caryatids = Image.open(refs / "halftone-3.jpg").convert("RGB")
    save(duotone(caryatids, DEEP, PARCHMENT, ULTRAMARINE), out / "caryatids.webp", 1920)

    ruins = Image.open(refs / "halftone-6.jpg").convert("RGB")
    save(duotone(ruins, DEEP, PARCHMENT, ULTRAMARINE), out / "ruins.webp", 1920)



if __name__ == "__main__":
    main()
