"""Floor-plan renderer + shared wall geometry (also used by the pixel validator)."""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

from .config import (CELL, DOOR, EXIT_GREEN, FURNITURE_FILL, INK, LABEL_FONT_PX,
                     MARGIN, PAPER, WALL)
from .layout import Layout, _edge


def font(px: int, bold: bool = True):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, px)
    except OSError:
        return ImageFont.load_default(size=px)


def image_size(rows: int, cols: int) -> tuple[int, int]:
    return 2 * MARGIN + cols * CELL, 2 * MARGIN + rows * CELL


def cell_origin(r: int, c: int) -> tuple[int, int]:
    return MARGIN + c * CELL, MARGIN + r * CELL


def segments(rows: int, cols: int):
    """Every wall segment of the grid, with a key describing what it separates.

    key = ("in", cellA, cellB)   wall between two rooms
    key = ("out", cell, side)    outer wall of a room
    """
    for r in range(rows + 1):
        for c in range(cols):
            x0, y = MARGIN + c * CELL, MARGIN + r * CELL
            if r == 0:
                key = ("out", (0, c), "N")
            elif r == rows:
                key = ("out", (rows - 1, c), "S")
            else:
                key = ("in", (r - 1, c), (r, c))
            yield {"orient": "h", "x0": x0, "y0": y, "x1": x0 + CELL, "y1": y, "key": key}
    for r in range(rows):
        for c in range(cols + 1):
            y0, x = MARGIN + r * CELL, MARGIN + c * CELL
            if c == 0:
                key = ("out", (r, 0), "W")
            elif c == cols:
                key = ("out", (r, cols - 1), "E")
            else:
                key = ("in", (r, c - 1), (r, c))
            yield {"orient": "v", "x0": x, "y0": y0, "x1": x, "y1": y0 + CELL, "key": key}


def is_gap(layout: Layout, key) -> bool:
    if key[0] == "in":
        return _edge(key[1], key[2]) in layout.doors
    return (key[1][0], key[1][1], key[2]) in layout.exits


def render(layout: Layout) -> Image.Image:
    w, h = image_size(layout.rows, layout.cols)
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    t = WALL // 2

    # furniture first so walls and text sit on top
    for r, c, xo, yo, sz, shape in layout.clutter:
        x0, y0 = cell_origin(r, c)
        box = [x0 + xo, y0 + yo, x0 + xo + sz, y0 + yo + sz]
        (d.rectangle if shape == "rect" else d.ellipse)(box, fill=FURNITURE_FILL, outline=(120, 120, 120))

    ef = font(16)
    for seg in segments(layout.rows, layout.cols):
        gap = is_gap(layout, seg["key"])
        x0, y0, x1, y1 = seg["x0"], seg["y0"], seg["x1"], seg["y1"]
        if seg["orient"] == "h":
            mid = (x0 + x1) // 2
            parts = [(x0 - t, mid - DOOR // 2)] + [(mid + DOOR // 2, x1 + t)] if gap else [(x0 - t, x1 + t)]
            for a, b in parts:
                d.rectangle([a, y0 - t, b, y0 + t], fill=INK)
        else:
            mid = (y0 + y1) // 2
            parts = [(y0 - t, mid - DOOR // 2)] + [(mid + DOOR // 2, y1 + t)] if gap else [(y0 - t, y1 + t)]
            for a, b in parts:
                d.rectangle([x0 - t, a, x0 + t, b], fill=INK)

        if gap and seg["key"][0] == "out":  # EXIT marker lives outside the strip the validator reads
            side = seg["key"][2]
            if side == "N":
                cx, cy = (x0 + x1) // 2, y0
                d.polygon([(cx - 7, cy - 10), (cx + 7, cy - 10), (cx, cy - 20)], fill=EXIT_GREEN)
                d.text((cx, cy - 36), "EXIT", font=ef, fill=EXIT_GREEN, anchor="mm")
            elif side == "S":
                cx, cy = (x0 + x1) // 2, y0
                d.polygon([(cx - 7, cy + 10), (cx + 7, cy + 10), (cx, cy + 20)], fill=EXIT_GREEN)
                d.text((cx, cy + 36), "EXIT", font=ef, fill=EXIT_GREEN, anchor="mm")
            elif side == "W":
                cx, cy = x0, (y0 + y1) // 2
                d.polygon([(cx - 10, cy - 7), (cx - 10, cy + 7), (cx - 20, cy)], fill=EXIT_GREEN)
                d.text((cx - 44, cy), "EXIT", font=ef, fill=EXIT_GREEN, anchor="mm")
            else:
                cx, cy = x0, (y0 + y1) // 2
                d.polygon([(cx + 10, cy - 7), (cx + 10, cy + 7), (cx + 20, cy)], fill=EXIT_GREEN)
                d.text((cx + 44, cy), "EXIT", font=ef, fill=EXIT_GREEN, anchor="mm")

    lf = font(LABEL_FONT_PX)
    for r in range(layout.rows):
        for c in range(layout.cols):
            x0, y0 = cell_origin(r, c)
            d.text((x0 + 12, y0 + 10), layout.labels[r][c], font=lf, fill=INK, anchor="la")
    return img
