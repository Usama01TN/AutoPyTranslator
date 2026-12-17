# Brand assets

| File | Use |
|---|---|
| `icon.svg`, `icon-*.png` (16 to 1024), `icon.ico` | App / project icon. `icon.ico` holds 16, 24, 32, 48, 64, 128 and 256 px and is used by `build_exe.py` for Windows executables. |
| `icon-transparent.svg` | The two speech bubbles without the rounded square, for placing on your own background. |
| `banner.svg`, `banner.png`, `banner@2x.png` | README banner (1600 x 500, and a 3200 x 1000 retina export). |
| `social-preview.svg`, `social-preview.png` | GitHub social preview, 1280 x 640. |

The SVGs contain no live text (everything is outlined), so they render identically without any font installed.

## The mark:

Two overlapping speech bubbles: a Latin **A** and an Arabic **ع** (*ain*). The yellow nods to Python without copying its logo.

| | Colour |
|---|---|
| Blue to violet gradient | `#3B82F6` `#6366F1` `#7C3AED` |
| Yellow accent | `#FFE066` to `#FFB000` |
| Ink (letters) | `#1B2559` |
| Banner background | `#070B1A` to `#121A3F` |

Typefaces: Inter (headline and text), JetBrains Mono (terminal), Noto Sans Arabic and Cairo (Arabic), all under the SIL Open Font License.
Keep clear space of at least a quarter of the icon's width around it, and use `icon-32.png` or larger for small UI.

## Regenerating:

```bash
pip install uharfbuzz fonttools cairosvg pillow
python assets/make_assets.py
```

Python 3 only. The fonts are downloaded once into `~/.cache/autopytranslator-assets`. Edit the palette and the layout functions at the top
of `make_assets.py`, and run it again.
