"""Mutation testing: deliberately break the pipeline and confirm the validators notice."""
from __future__ import annotations

import json
import random
from pathlib import Path

from .layout import Layout, _edge
from .perturb import perturb
from .render import render
from .validate import check_image, check_tasks


def _render_like(layout: Layout, style: str, seed: int):
    img = render(layout)
    return perturb(img, seed) if style == "noisy" else img


def run(data_dir: Path, n: int = 40, seed: int = 0) -> dict:
    rng = random.Random(seed)
    tasks = [json.loads(l) for l in (data_dir / "tasks.jsonl").read_text().splitlines()]
    by_img: dict[str, list[dict]] = {}
    for t in tasks:
        by_img.setdefault(t["image_id"], []).append(t)
    ids = sorted(by_img)
    results = {"drop_door": [0, 0], "add_door": [0, 0], "drop_exit": [0, 0], "flip_answer_key": [0, 0]}

    for _ in range(n):
        iid = rng.choice(ids)
        gt = json.loads((data_dir / "ground_truth" / f"{iid}.json").read_text())
        layout = Layout.from_dict(gt["layout"])
        style, iseed = gt["config"]["style"], gt["image_seed"]

        # (a) renderer bug: a doorway silently disappears from the image
        m = layout.copy(); m.doors.discard(rng.choice(sorted(layout.doors)))
        results["drop_door"][1] += 1
        results["drop_door"][0] += bool(check_image(_render_like(m, style, iseed), layout))

        # (b) renderer bug: a phantom doorway appears
        missing = [e for e in layout.all_adjacent_pairs() if e not in layout.doors]
        if missing:
            m = layout.copy(); m.doors.add(rng.choice(missing))
            results["add_door"][1] += 1
            results["add_door"][0] += bool(check_image(_render_like(m, style, iseed), layout))

        # (c) renderer bug: an exit is not drawn
        m = layout.copy(); m.exits.discard(rng.choice(sorted(layout.exits)))
        results["drop_exit"][1] += 1
        results["drop_exit"][0] += bool(check_image(_render_like(m, style, iseed), layout))

        # (d) answer-key bug: a stored answer is wrong
        img = _render_like(layout, style, iseed)
        bad = [dict(t) for t in by_img[iid]]
        victim = rng.choice(bad)
        victim["answer"] = ("no" if victim["answer"] == "yes" else "yes") if victim["answer_type"] == "yesno" \
            else victim["answer"] + rng.choice([-1, 1]) if victim["answer"] > 1 else victim["answer"] + 1
        results["flip_answer_key"][1] += 1
        results["flip_answer_key"][0] += bool(check_tasks(img, layout, bad))

    return {k: {"caught": c, "total": t, "rate": round(c / t, 3) if t else None}
            for k, (c, t) in results.items()}
