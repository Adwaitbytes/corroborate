"""Recolour and size the designer-supplied reference art for the site.

Usage: python app/web/scripts/prepare_reference_art.py REFS_DIR OUT_DIR

Inputs (see public/CREDITS.md): halftone-1/3/6.jpg by @alimdesigner_, footer-7.jpg by Yasir Noori.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageOps

PARCHMENT = (242, 232, 213)
PARCHMENT_DARK = (239, 228, 204)
ULTRAMARINE = (30, 59, 214)
DEEP = (11, 26, 122)
INK = (7, 11, 38)


def save(im: Image.Image, path: Path, width: int, quality: int = 80) -> None:
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.Resampling.LANCZOS)
    im.save(path, quality=quality, method=6)


def duotone(
    src: Image.Image,
    dark: tuple[int, int, int],
    light: tuple[int, int, int],
    mid: tuple[int, int, int] | None = None,
    paper: int = 256,
) -> Image.Image:
    gray = ImageOps.autocontrast(ImageOps.grayscale(src), cutoff=0.5)
    if paper < 256:
        # Snap the paper texture to one flat tone so the art meets the page background without a seam.
        gray = gray.point(lambda v: 255 if v >= paper else round(v * 255 / paper))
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

    # The dune engraving only: everything below the footer text of the reference.
    dune = Image.open(refs / "footer-7.jpg").convert("RGB")
    dune = dune.crop((0, int(dune.height * 0.36), dune.width, dune.height))
    save(duotone(dune, ULTRAMARINE, PARCHMENT, paper=200), out / "footer-dune.webp", 2048)
    save(duotone(dune, PARCHMENT_DARK, INK, paper=200), out / "footer-dune-dark.webp", 2048)


if __name__ == "__main__":
    main()
