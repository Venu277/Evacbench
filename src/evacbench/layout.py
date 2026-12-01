"""Random floor-plan layouts. The Layout object is the single source of ground truth."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

Cell = tuple[int, int]


def _edge(a: Cell, b: Cell) -> tuple[Cell, Cell]:
    return (a, b) if a <= b else (b, a)


@dataclass
class Layout:
    rows: int
    cols: int
    labels: list[list[str]]                    # labels[r][c]
    doors: set[tuple[Cell, Cell]]              # doorways between adjacent cells
    exits: set[tuple[int, int, str]]           # (r, c, side) openings in the outer wall
    clutter: list[tuple[int, int, int, int, int, str]] = field(default_factory=list)
    # clutter item: (r, c, x_off, y_off, size, shape) -- purely decorative

    # -- (de)serialisation -----------------------------------------------------
    def to_dict(self) -> dict:
        return {
            "rows": self.rows,
            "cols": self.cols,
            "labels": self.labels,
            "doors": sorted([list(map(list, d)) for d in self.doors]),
            "exits": sorted([list(e) for e in self.exits]),
            "clutter": [list(c) for c in self.clutter],
        }

    @staticmethod
    def from_dict(d: dict) -> "Layout":
        return Layout(
            rows=d["rows"],
            cols=d["cols"],
            labels=d["labels"],
            doors={_edge(tuple(a), tuple(b)) for a, b in d["doors"]},
            exits={(e[0], e[1], e[2]) for e in d["exits"]},
            clutter=[tuple(c) for c in d.get("clutter", [])],
        )

    def copy(self) -> "Layout":
        return Layout.from_dict(self.to_dict())

    def all_adjacent_pairs(self) -> list[tuple[Cell, Cell]]:
        out = []
        for r in range(self.rows):
            for c in range(self.cols):
                if c + 1 < self.cols:
                    out.append(_edge((r, c), (r, c + 1)))
                if r + 1 < self.rows:
                    out.append(_edge((r, c), (r + 1, c)))
        return out


def generate_layout(rng: random.Random, size: int, loops: str, clutter: str) -> Layout:
    rows = cols = size
    cells = [(r, c) for r in range(rows) for c in range(cols)]

    # randomised Kruskal spanning tree -> every room reachable, no loops
    parent = {c: c for c in cells}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    tmp = Layout(rows, cols, [], set(), set())
    pairs = tmp.all_adjacent_pairs()
    rng.shuffle(pairs)
    doors, leftover = set(), []
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
            doors.add((a, b))
        else:
            leftover.append((a, b))

    if loops == "looped":
        n_extra = min(len(leftover), max(2, (rows * cols) // 4))
        doors.update(rng.sample(leftover, n_extra))

    # exits: 1-3 openings in the outer wall, each in a different room
    slots = []
    for r in range(rows):
        for c in range(cols):
            if r == 0:
                slots.append((r, c, "N"))
            if r == rows - 1:
                slots.append((r, c, "S"))
            if c == 0:
                slots.append((r, c, "W"))
            if c == cols - 1:
                slots.append((r, c, "E"))
    rng.shuffle(slots)
    n_exits = rng.choice([1, 2, 2, 3])
    exits, used_rooms = set(), set()
    for s in slots:
        if (s[0], s[1]) in used_rooms:
            continue
        exits.add(s)
        used_rooms.add((s[0], s[1]))
        if len(exits) == n_exits:
            break

    # unique, shuffled labels so numbering never leaks adjacency
    nums = list(range(1, rows * cols + 1))
    rng.shuffle(nums)
    labels = [[f"R{nums[r * cols + c]}" for c in range(cols)] for r in range(rows)]

    # decorative furniture, kept >=30 px away from every wall
    items = []
    if clutter == "high":
        for r, c in cells:
            for _ in range(rng.choice([0, 1, 2, 2])):
                sz = rng.randint(12, 22)
                items.append((r, c, rng.randint(32, 78 - sz), rng.randint(46, 78 - sz),
                              sz, rng.choice(["rect", "ellipse"])))
    return Layout(rows, cols, labels, doors, exits, items)
