"""Generate the app icon (phase 7): ``icon.png`` and ``icon.ico`` next to ``ui/``.

One idea, the app's: a kanji with its furigana above it. Rounded dark square, "文" in paper color,
and "ぶん" in vermilion above. Run it by hand when the icon should change (only Pillow is needed;
not an app dependency):

    python packaging/make_icon.py

It writes ``src/furiganar/ui/icon.png`` (512×512, for the README and installer) and
``src/furiganar/ui/icon.ico`` (16, 24, 32, 48, 64, 128, 256; used by the window and .exe).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "src" / "furiganar" / "ui"

# Editor colors (editor.css): paper, ink, and the vermilion of furigana.
PAPER = (252, 251, 248, 255)
INK = (31, 31, 31, 255)
VERMILION = (192, 57, 43, 255)
FONT = "C:/Windows/Fonts/BIZ-UDMinchoM.ttc"
ICON_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def draw(side: int = 1024) -> Image.Image:
    """Draw the icon at a large size; it is then resized to each target size."""
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    brush = ImageDraw.Draw(canvas)
    radius = int(side * 0.22)
    brush.rounded_rectangle((0, 0, side - 1, side - 1), radius=radius, fill=INK)

    kanji = ImageFont.truetype(FONT, int(side * 0.50), index=0)
    reading = ImageFont.truetype(FONT, int(side * 0.165), index=0)
    # Reading above and kanji below, with room on all four sides.
    brush.text((side * 0.5, side * 0.275), "ぶん", font=reading, fill=VERMILION, anchor="mm")
    brush.text((side * 0.5, side * 0.625), "文", font=kanji, fill=PAPER, anchor="mm")
    return canvas


def main() -> None:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    large = draw()
    large.resize((512, 512), Image.LANCZOS).save(DESTINATION / "icon.png")
    # The .ico with its sizes: Pillow saves them via `sizes` (downscaled from the large image, with LANCZOS).
    large.save(DESTINATION / "icon.ico", sizes=ICON_SIZES)
    print("Wrote:", DESTINATION / "icon.png", "and", DESTINATION / "icon.ico")


if __name__ == "__main__":
    main()
