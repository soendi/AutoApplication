"""Erzeugt die kleinen Symbole des dunklen Farbschemas (Haken und Pfeile).

Qt-Stylesheets koennen Haken und Pfeile nur als Bilddatei zeigen. Jedes Symbol
entsteht in drei Groessen (1x, 2x, 3x) fuer skalierte Bildschirme.
Aufruf: ``python packaging/make_ui_icons.py`` (benoetigt Pillow).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

TARGET = Path(__file__).resolve().parent.parent / "src" / "autoapplication" / "data"
OVERSAMPLE = 8

# Name: Groesse, Linienzug (in Pixeln bei 1x), Strichbreite, Farbe
ICONS = {
    "ui-check": ((14, 14), [(3.2, 7.4), (5.9, 10.0), (10.8, 4.4)], 1.9, "#ffffff"),
    "ui-arrow-up": ((10, 8), [(2, 5.5), (5, 2.5), (8, 5.5)], 1.5, "#c3cad6"),
    "ui-arrow-down": ((10, 8), [(2, 2.5), (5, 5.5), (8, 2.5)], 1.5, "#c3cad6"),
    "ui-arrow-up-off": ((10, 8), [(2, 5.5), (5, 2.5), (8, 5.5)], 1.5, "#5b6472"),
    "ui-arrow-down-off": ((10, 8), [(2, 2.5), (5, 5.5), (8, 2.5)], 1.5, "#5b6472"),
}


def draw(size, points, width, color, scale) -> Image.Image:
    factor = scale * OVERSAMPLE
    mask = Image.new("L", (size[0] * factor, size[1] * factor), 0)
    painter = ImageDraw.Draw(mask)
    line = [(x * factor, y * factor) for x, y in points]
    painter.line(line, fill=255, width=round(width * factor), joint="curve")
    radius = width * factor / 2
    for x, y in (line[0], line[-1]):
        painter.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
    mask = mask.resize((size[0] * scale, size[1] * scale), Image.LANCZOS)
    image = Image.new("RGBA", mask.size, color)
    image.putalpha(mask)
    return image


if __name__ == "__main__":
    for name, (size, points, width, color) in ICONS.items():
        for scale in (1, 2, 3):
            suffix = "" if scale == 1 else f"@{scale}x"
            draw(size, points, width, color, scale).save(TARGET / f"{name}{suffix}.png")
