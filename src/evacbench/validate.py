"""Independent validators.

1. check_layout   : structural sanity + ambiguity filters (unique labels, connected, legible).
2. pixel_plan     : rebuild the plan from the RENDERED PIXELS only (wall-strip sampling),
                    without reading the ground-truth doors/exits.
3. check_image    : pixel plan must equal the ground-truth plan  -> the image really contains the evidence.
4. check_tasks    : re-answer every question on the pixel plan; must equal the stored key.
Labels are taken from layout metadata (no OCR); legibility is covered by font-size and ink checks.
"""
from __future__ import annotations

from collections import Counter

import numpy as np
from PIL import Image

from .config import CELL, DOOR, LABEL_FONT_PX, MIN_LABEL_PX, WALL
from .layout import Layout
from .questions import QTYPES
from .render import cell_origin, segments
from .solve import Plan

WALL_MIN, GAP_MAX = 0.55, 0.25   # observed: walls >= 0.78, gaps == 0.00 (clean and noisy)
DARK = 140


def check_layout(layout: Layout) -> list[str]:
    problems = []
    flat = [l for row in layout.labels for l in row]
    if len(set(flat)) != len(flat):
        problems.append("duplicate room labels")
    if LABEL_FONT_PX < MIN_LABEL_PX:
        problems.append("labels below minimum legible size")
    plan = Plan.from_layout(layout)
    start = next(iter(plan.adj))
    if any(plan.distance(start, r) < 0 for r in plan.adj):
        problems.append("plan is not fully connected")
    if plan.n_exits() < 1:
        problems.append("no exit")
    return problems


def _strip_dark_fraction(gray: np.ndarray, seg: dict) -> float:
    t = WALL // 2 + 1
    if seg["orient"] == "h":
        mid = (seg["x0"] + seg["x1"]) // 2
        patch = gray[seg["y0"] - t: seg["y0"] + t + 1, mid - DOOR // 2 + 4: mid + DOOR // 2 - 3]
    else:
        mid = (seg["y0"] + seg["y1"]) // 2
        patch = gray[mid - DOOR // 2 + 4: mid + DOOR // 2 - 3, seg["x0"] - t: seg["x0"] + t + 1]
    return float((patch < DARK).mean())


def pixel_plan(img: Image.Image, layout: Layout):
    """Return (Plan, ambiguous_segments, blank_labels) reconstructed from pixels only.

    Only public geometry (grid size, label text positions) is read from the layout.
    """
    gray = np.asarray(img.convert("L"))
    lab = lambda rc: layout.labels[rc[0]][rc[1]]
    adj = {lab((r, c)): set() for r in range(layout.rows) for c in range(layout.cols)}
    exits: Counter = Counter()
    ambiguous = []
    for seg in segments(layout.rows, layout.cols):
        frac = _strip_dark_fraction(gray, seg)
        if frac >= WALL_MIN:
            continue
        if frac > GAP_MAX:
            ambiguous.append((seg["key"], round(frac, 2)))
            continue
        key = seg["key"]
        if key[0] == "in":
            adj[lab(key[1])].add(lab(key[2]))
            adj[lab(key[2])].add(lab(key[1]))
        else:
            exits[lab(key[1])] += 1
    blank = []
    for r in range(layout.rows):
        for c in range(layout.cols):
            x0, y0 = cell_origin(r, c)
            n = len(layout.labels[r][c])
            box = gray[y0 + 8: y0 + 8 + LABEL_FONT_PX + 4, x0 + 10: x0 + 10 + 14 * n]
            if (box < 170).mean() < 0.05:
                blank.append(layout.labels[r][c])
    return Plan(adj, exits), ambiguous, blank


def _plans_equal(a: Plan, b: Plan) -> list[str]:
    diffs = []
    for room in sorted(a.adj):
        if a.adj[room] != b.adj.get(room):
            diffs.append(f"doorways of {room}: truth={sorted(a.adj[room])} pixels={sorted(b.adj.get(room, []))}")
        if a.exits[room] != b.exits[room]:
            diffs.append(f"exits of {room}: truth={a.exits[room]} pixels={b.exits[room]}")
    return diffs


def check_image(img: Image.Image, layout: Layout) -> list[str]:
    problems = []
    pp, ambiguous, blank = pixel_plan(img, layout)
    if ambiguous:
        problems.append(f"ambiguous wall/gap strips: {ambiguous[:3]}")
    if blank:
        problems.append(f"illegible/missing labels: {blank[:3]}")
    problems += _plans_equal(Plan.from_layout(layout), pp)
    return problems


def answer_task(plan: Plan, t: dict):
    import re
    q, qt = t["question"], t["qtype"]
    rooms = re.findall(r"\bR\d+\b", q)
    if qt == "Q1_count_exits":
        return plan.n_exits()
    if qt == "Q2_count_doorways":
        return plan.n_doorways(rooms[0])
    if qt == "Q3_avoid_room":
        return "yes" if plan.can_reach_avoiding(rooms[0], rooms[1], rooms[2]) else "no"
    if qt == "Q4_exit_distance":
        return plan.hops_to_outside(rooms[0])
    raise ValueError(qt)


def check_tasks(img: Image.Image, layout: Layout, tasks: list[dict]) -> list[str]:
    """Answers must be recoverable from the image alone."""
    pp, _, _ = pixel_plan(img, layout)
    problems = []
    for t in tasks:
        if t["qtype"] not in QTYPES:
            problems.append(f"{t['task_id']}: unknown qtype")
            continue
        got = answer_task(pp, t)
        if got != t["answer"]:
            problems.append(f"{t['task_id']}: key={t['answer']!r} but pixels imply {got!r}")
        if t["qtype"] == "Q4_exit_distance" and t["answer"] < 1:
            problems.append(f"{t['task_id']}: unreachable exit")
    return problems
