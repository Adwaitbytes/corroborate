# README asset credits

These images are not covered by the project's MIT licence: they contain or reproduce third-party artwork.

| File | Source | Licence | Changes |
|---|---|---|---|
| `banner-light.png`, `banner-dark.png` | Halftone statue artwork by [@alimdesigner_](https://x.com/alimdesigner_) (`app/web/public/hero-laurel.webp`), posted for free use in projects | Free use, credit given; not MIT | Cropped and composed with the wordmark by `make_banner.py`. Type: Instrument Serif, Geist Mono (SIL OFL) |
| `screen-verdict-*.png`, `screen-graph-path-*.png` | Screenshots of https://corroborate.vercel.app/check | Site interface by Adwait Keshari; any artwork shown keeps its own licence, see [app/web/public/CREDITS.md](../../app/web/public/CREDITS.md) | Cropped |

Site artwork credits, including the Hippocrates bust photograph (Wellcome Collection M0015717, CC BY 4.0), are in [app/web/public/CREDITS.md](../../app/web/public/CREDITS.md).

Regenerate the banners with `uv run --with pillow python docs/assets/make_banner.py` (fonts read from `~/Library/Fonts` or `FONT_DIR`).
