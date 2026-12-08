"""Draw the Steam Workshop preview image, docs/workshop/preview.png (512x512).

A dark steel gradient, a Bebas Neue caps title (the game's own font), and a pile of the game's
own duffel bag sprite, each crossed out in red, with the SMG round that ends up inside them.
Sprites are cropped from the sourcerects in the vanilla item XML. Needs Pillow.

Usage: python -I -B tools/workshop_preview.py [<Barotrauma install dir>] [--out FILE]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from build import find_game_dir

REPO_DIR = Path(__file__).resolve().parent.parent
OUT = REPO_DIR / "docs" / "workshop" / "preview.png"
W = H = 512
TOP = (58, 70, 78)
BOTTOM = (18, 22, 26)
FILL = (236, 232, 222, 255)
STROKE = (20, 24, 28, 255)
CROSS = (180, 20, 44, 255)
# Sprite sourcerects from the vanilla item XML (1.15.34.1):
# duffelbag, Content/Items/Jobgear/misc.xml; smground InventoryIcon, Content/Items/Weapons/weapons.xml.
BAG = ("Content/Items/Jobgear/MiscJobGear.png", (612, 398, 206, 114))
ROUND = ("Content/Items/InventoryIconAtlas.png", (896, 960, 64, 64))


def sprite(game: Path, entry: tuple[str, tuple[int, int, int, int]]) -> Image.Image:
    """Return one sprite cropped from its texture and trimmed to its visible pixels."""
    path, (x, y, w, h) = entry
    img = Image.open(game / path).convert("RGBA").crop((x, y, x + w, y + h))
    box = img.getbbox()
    return img.crop(box) if box else img


def background() -> Image.Image:
    """Return the vertical steel gradient."""
    img = Image.new("RGBA", (W, H))
    draw = ImageDraw.Draw(img)
    for row in range(H):
        t = row / (H - 1)
        colour = tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM))
        draw.line([(0, row), (W, row)], fill=colour + (255,))
    return img


def title(img: Image.Image, font_path: Path, text: str, size: int, cy: int) -> None:
    """Draw one centred caps title line, shrunk to fit the width."""
    draw = ImageDraw.Draw(img)
    while True:
        font = ImageFont.truetype(str(font_path), size)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font, stroke_width=4)
        if right - left <= W - 36 or size <= 20:
            break
        size -= 2
    x = (W - (right - left)) // 2 - left
    y = cy - (bottom - top) // 2 - top
    draw.text((x, y), text, font=font, fill=FILL, stroke_width=4, stroke_fill=STROKE)


def paste(img: Image.Image, sp: Image.Image, cx: int, cy: int, width: int) -> tuple[int, int, int, int]:
    """Paste a sprite scaled to the given width, centred on (cx, cy); return its box."""
    height = round(sp.height * width / sp.width)
    scaled = sp.resize((width, height), Image.LANCZOS)
    x, y = cx - width // 2, cy - height // 2
    img.alpha_composite(scaled, (x, y))
    return x, y, x + width, y + height


def cross(img: Image.Image, box: tuple[int, int, int, int], width: int = 9) -> None:
    """Draw a red X over a box."""
    draw = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    draw.line([(x0, y0), (x1, y1)], fill=CROSS, width=width)
    draw.line([(x0, y1), (x1, y0)], fill=CROSS, width=width)


def main() -> None:
    """Draw the preview and write it to docs/workshop/preview.png (or --out)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("game_dir", nargs="?", help="Barotrauma install folder (else BAROTRAUMA_DIR or Steam)")
    parser.add_argument("--out", type=Path, default=OUT, help="output PNG path")
    args = parser.parse_args()
    game = find_game_dir(args.game_dir)
    font = game / "Content" / "Fonts" / "BebasNeue-Regular.otf"
    bag, rnd = sprite(game, BAG), sprite(game, ROUND)

    img = background()
    title(img, font, "OUTPOST", 118, 78)
    title(img, font, "DUFFEL BAG FIX", 64, 162)
    # A pile of bags (two at the back, one in front), crossed out once as a whole.
    boxes = [paste(img, bag, cx, cy, width) for cx, cy, width in ((166, 296, 200), (346, 296, 200), (256, 378, 236))]
    pile = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    cross(img, (pile[0] + 40, pile[1] - 6, pile[2] - 40, pile[3] + 6), width=16)
    paste(img, rnd, 448, 462, 64)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(args.out, optimize=True)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
