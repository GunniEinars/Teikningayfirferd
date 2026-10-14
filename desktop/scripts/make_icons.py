"""Generate the Tauri desktop icon set from a single drawn mark.

Run once (or whenever the mark changes):  python desktop/scripts/make_icons.py
Uses Pillow; writes PNGs and a multi-size .ico into src-tauri/icons/.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "src-tauri" / "icons"
BG = (16, 34, 58, 255)       # deep navy
FG = (94, 194, 255, 255)     # technical blue
ACCENT = (255, 196, 84, 255)  # amber accent


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_mark(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = max(2, size // 6)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=BG)
    # A stylised sheet with a corner registration mark and a highlighted region.
    m = size * 0.16
    sheet = [m, m * 0.85, size - m, size - m * 0.85]
    d.rounded_rectangle(sheet, radius=max(1, size // 28), fill=(255, 255, 255, 235))
    inner = [sheet[0] + size * 0.08, sheet[1] + size * 0.10,
             sheet[2] - size * 0.06, sheet[3] - size * 0.16]
    d.rectangle(inner, outline=(120, 140, 165, 255), width=max(1, size // 48))
    hl = [inner[0] + size * 0.10, inner[1] + size * 0.14,
          inner[0] + size * 0.44, inner[1] + size * 0.34]
    d.rectangle(hl, fill=ACCENT)
    d.line([hl[0], hl[3] + size * 0.10, hl[2], hl[3] + size * 0.10],
           fill=FG, width=max(1, size // 40))
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sizes = {"32x32.png": 32, "128x128.png": 128,
             "128x128@2x.png": 256, "icon.png": 512}
    for name, px in sizes.items():
        draw_mark(px).save(OUT / name)
    base = draw_mark(256)
    base.save(OUT / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (256, 256)])
    print(f"Wrote {len(sizes) + 1} icon files to {OUT}")


if __name__ == "__main__":
    main()
