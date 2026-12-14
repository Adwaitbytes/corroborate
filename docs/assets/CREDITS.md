# README asset credits

| File | Source | Licence | Changes |
|---|---|---|---|
| `banner-light.png`, `banner-dark.png` | Halftone statue artwork by [@alimdesigner_](https://x.com/alimdesigner_) (`app/web/public/hero-laurel.webp`), shared for free use in projects | Free use, credit given | Cropped and composed with the wordmark by `make_banner.py`. Type: Instrument Serif, Geist Mono (SIL OFL) |
| `screen-landing-*.jpg` | Screenshot of https://corroborate.vercel.app; contains the same statue artwork | Free use, credit given | Cropped |
| `screen-verdict-*.png`, `screen-graph-path-*.png` | Screenshots of https://corroborate.vercel.app/check | MIT, as the project | Cropped |

Regenerate the banners with `uv run --with pillow python docs/assets/make_banner.py` (fonts read from `~/Library/Fonts` or `FONT_DIR`).
