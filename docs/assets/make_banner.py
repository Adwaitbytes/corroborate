"""Render the README banner (light and dark) from the site's halftone art.

uv run --with pillow python docs/assets/make_banner.py

Fonts: Instrument Serif, Geist and Geist Mono (all OFL) from ~/Library/Fonts or FONT_DIR.
Art: app/web/public/hero-laurel.webp, credited in docs/assets/CREDITS.md.
"""

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "assets"
FONT_DIR = Path(os.environ.get("FONT_DIR", Path.home() / "Library" / "Fonts"))
ART = ROOT / "app" / "web" / "public" / "hero-laurel.webp"

SCALE = 2
W, H = 1600 * SCALE, 560 * SCALE
ULTRAMARINE = (30, 59, 214)
INK = (10, 24, 104)
PARCHMENT = (242, 232, 213)

WORDMARK = "Corroborate"
TAGLINE = "Every clinical claim, traced to the trial behind it."
EYEBROW = "EVIDENCE GRAPH  ·  HYDRADB + SELFGRAPH"
FOOTER = "corroborate.vercel.app"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size * SCALE)


def tracked(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    f: ImageFont.FreeTypeFont,
    fill: tuple[int, ...],
    tracking: float,
) -> None:
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += int(draw.textlength(ch, font=f) + tracking * SCALE)


def dot_grid(size: tuple[int, int], color: tuple[int, int, int], alpha: int, step: int) -> Image.Image:
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    r = SCALE
    for y in range(step // 2, size[1], step):
        for x in range(step // 2, size[0], step):
            d.ellipse((x - r, y - r, x + r, y + r), fill=(*color, alpha))
    return layer


def statue(width: int, height: int) -> Image.Image:
    art = Image.open(ART).convert("RGB")
    # Crop around the laurel and face; the art's left half is empty field.
    left = 1080
    box_w = art.width - left
    box_h = int(box_w * height / width)
    top = 40
    return art.crop((left, top, left + box_w, top + box_h)).resize((width, height), Image.Resampling.LANCZOS)


def text_block(img: Image.Image, fg: tuple[int, int, int], muted: tuple[int, int, int, int], x: int) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tracked(d, (x, 120 * SCALE), EYEBROW, font("GeistMono-500.ttf", 15), muted, 2.2)
    d.text((x - 6 * SCALE, 150 * SCALE), WORDMARK, font=font("InstrumentSerif-400.ttf", 168), fill=fg)
    d.text((x, 352 * SCALE), TAGLINE, font=font("InstrumentSerif-400-italic.ttf", 38), fill=fg)
    d.line((x, 448 * SCALE, x + 56 * SCALE, 448 * SCALE), fill=muted, width=2 * SCALE)
    tracked(d, (x, 464 * SCALE), FOOTER, font("GeistMono-400.ttf", 15), muted, 0.6)
    img.alpha_composite(layer)


def rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def light() -> Image.Image:
    img = Image.new("RGBA", (W, H), (*PARCHMENT, 255))
    img.alpha_composite(dot_grid((W, H), ULTRAMARINE, 22, 22 * SCALE))
    inset = 28 * SCALE
    pw, ph = 640 * SCALE, H - 2 * inset
    panel = statue(pw, ph).convert("RGBA")
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (W - inset - pw, inset + 10 * SCALE, W - inset, inset + ph + 10 * SCALE), radius=22 * SCALE, fill=(*INK, 70)
    )
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18 * SCALE)))
    panel.putalpha(rounded_mask((pw, ph), 22 * SCALE))
    img.alpha_composite(panel, (W - inset - pw, inset))
    text_block(img, ULTRAMARINE, (*INK, 170), 88 * SCALE)
    return img


def dark() -> Image.Image:
    img = Image.new("RGBA", (W, H), (*INK, 255))
    img.alpha_composite(dot_grid((W, H), PARCHMENT, 16, 22 * SCALE))
    pw = 760 * SCALE
    panel = statue(pw, H).convert("RGBA")
    # Fade the art's left edge into the field so the statue emerges from the ink.
    fade = Image.new("L", (pw, H), 255)
    fd = ImageDraw.Draw(fade)
    ramp = 300 * SCALE
    for x in range(ramp):
        fd.line((x, 0, x, H), fill=int(255 * (x / ramp) ** 1.6))
    panel.putalpha(fade)
    img.alpha_composite(panel, (W - pw, 0))
    text_block(img, PARCHMENT, (*PARCHMENT, 175), 88 * SCALE)
    return img


def save(img: Image.Image, name: str) -> None:
    out = img.convert("RGB").resize((W // SCALE, H // SCALE), Image.Resampling.LANCZOS)
    out.save(OUT / name, optimize=True)


if __name__ == "__main__":
    save(light(), "banner-light.png")
    save(dark(), "banner-dark.png")
