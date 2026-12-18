"""Icona dell'app disegnata con Pillow: pellicola ambra su fondo scuro.

La usano l'area di notifica (in memoria) e la build (packaging/make_icon.py → icon.ico).
"""

from __future__ import annotations

from PIL import Image, ImageDraw

BG = (20, 17, 15, 255)
AMBER = (242, 181, 68, 255)


def draw(size: int = 256) -> Image.Image:
    scale = 4  # disegno grande e rimpicciolisco: bordi morbidi
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.22), fill=BG)

    # Fotogramma della pellicola
    m = s * 0.18
    w = max(1, int(s * 0.07))
    left, top, right, bottom = m, s * 0.2, s - m, s * 0.8
    d.rounded_rectangle((left, top, right, bottom), radius=int(s * 0.06), outline=AMBER, width=w)
    strip = (right - left) * 0.24
    d.line((left + strip, top, left + strip, bottom), fill=AMBER, width=w)
    d.line((right - strip, top, right - strip, bottom), fill=AMBER, width=w)
    # Fori laterali
    hole = s * 0.045
    for i in range(3):
        cy = top + (bottom - top) * (0.25 + 0.25 * i)
        for cx in (left + strip / 2, right - strip / 2):
            d.rounded_rectangle((cx - hole, cy - hole, cx + hole, cy + hole), radius=int(hole * 0.4), fill=AMBER)
    # Tasto play al centro
    cx, cy = s / 2, s / 2
    t = s * 0.1
    d.polygon([(cx - t * 0.7, cy - t), (cx - t * 0.7, cy + t), (cx + t, cy)], fill=AMBER)

    return img.resize((size, size), Image.LANCZOS)


def save_ico(path: str) -> None:
    img = draw(256)
    img.save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
