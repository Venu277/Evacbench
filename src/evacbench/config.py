"""Global constants and the factorial variation grid."""
from __future__ import annotations

import itertools
from dataclasses import dataclass

# ---- rendering geometry (pixels) -------------------------------------------
CELL = 110          # side of one room cell
MARGIN = 80         # white border around the plan (room for EXIT labels)
WALL = 6            # wall thickness
DOOR = 44           # doorway gap width
LABEL_FONT_PX = 18
MIN_LABEL_PX = 14   # ambiguity filter: labels smaller than this are rejected
INK = (25, 25, 25)
PAPER = (255, 255, 255)
EXIT_GREEN = (0, 140, 60)
FURNITURE_FILL = (200, 200, 200)

# ---- variation grid (full factorial: 4 x 2 x 2 x 2 = 32 cells) -------------
SIZES = [3, 4, 5, 6]            # n x n rooms
STYLES = ["clean", "noisy"]     # noisy = tint, blur, noise, JPEG artefacts
LOOPS = ["tree", "looped"]      # tree = exactly one route between rooms
CLUTTER = ["none", "high"]      # furniture decoys inside rooms


@dataclass(frozen=True)
class CellConfig:
    size: int
    style: str
    loops: str
    clutter: str

    @property
    def key(self) -> str:
        return f"{self.size}x{self.size}-{self.style}-{self.loops}-{self.clutter}"


def factorial_grid(sizes=None, styles=None, loops=None, clutter=None) -> list[CellConfig]:
    return [
        CellConfig(s, st, lp, cl)
        for s, st, lp, cl in itertools.product(
            sizes or SIZES, styles or STYLES, loops or LOOPS, clutter or CLUTTER
        )
    ]
