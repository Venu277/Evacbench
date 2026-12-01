"""End-to-end generation: layout -> render -> questions -> validate -> write dataset."""
from __future__ import annotations

import hashlib
import json
import platform
import random
from collections import Counter
from pathlib import Path

import numpy as np
import PIL

from . import __version__
from .config import CellConfig, factorial_grid
from .layout import generate_layout
from .perturb import perturb
from .questions import make_tasks
from .render import render
from .solve import Plan
from .validate import check_image, check_layout, check_tasks


def _seed(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_one(cfg: CellConfig, seed: int, image_id: str):
    """Returns (image, layout, tasks, problems)."""
    rng = random.Random(seed)
    layout = generate_layout(rng, cfg.size, cfg.loops, cfg.clutter)
    img = render(layout)
    if cfg.style == "noisy":
        img = perturb(img, seed)
    meta = {"size": cfg.size, "n_rooms": cfg.size ** 2, "style": cfg.style,
            "loops": cfg.loops, "clutter": cfg.clutter, "cell": cfg.key}
    tasks = make_tasks(Plan.from_layout(layout), rng, meta, image_id)
    problems = check_layout(layout) + check_image(img, layout) + check_tasks(img, layout, tasks)
    return img, layout, tasks, problems


def generate(out: Path, per_cell: int = 3, seed: int = 0, grid: list[CellConfig] | None = None,
             max_attempts: int = 8, log=print) -> dict:
    out = Path(out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "ground_truth").mkdir(exist_ok=True)
    grid = grid or factorial_grid()
    all_tasks, rejects, n_img = [], [], 0

    for cfg in grid:
        for k in range(per_cell):
            for attempt in range(max_attempts):
                s = _seed(seed, cfg.key, k, attempt)
                image_id = f"img_{n_img + 1:04d}"
                img, layout, tasks, problems = build_one(cfg, s, image_id)
                if not problems:
                    break
                rejects.append({"cell": cfg.key, "seed": s, "attempt": attempt, "problems": problems[:5]})
            else:
                log(f"  gave up on {cfg.key} #{k}")
                continue
            img.save(out / "images" / f"{image_id}.png")
            (out / "ground_truth" / f"{image_id}.json").write_text(json.dumps(
                {"image_id": image_id, "image_seed": s, "config": cfg.__dict__, "layout": layout.to_dict()},
                indent=1))
            all_tasks += tasks
            n_img += 1
        log(f"  {cfg.key:28s} done  (images so far: {n_img})")

    with open(out / "tasks.jsonl", "w") as f:
        for t in all_tasks:
            f.write(json.dumps(t) + "\n")
    with open(out / "rejects.jsonl", "w") as f:
        for r in rejects:
            f.write(json.dumps(r) + "\n")
    manifest = {
        "evacbench_version": __version__, "base_seed": seed, "per_cell": per_cell,
        "n_images": n_img, "n_tasks": len(all_tasks), "n_rejected_candidates": len(rejects),
        "python": platform.python_version(), "pillow": PIL.__version__, "numpy": np.__version__,
        "sha256": {"tasks.jsonl": _sha(out / "tasks.jsonl"),
                   "images": {p.name: _sha(p) for p in sorted((out / "images").glob("*.png"))}},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def stats(data_dir: Path) -> str:
    tasks = [json.loads(l) for l in (Path(data_dir) / "tasks.jsonl").read_text().splitlines()]
    lines = [f"tasks: {len(tasks)}   images: {len({t['image_id'] for t in tasks})}"]
    for field in ("qtype", "style", "size", "loops", "clutter"):
        c = Counter(t[field] for t in tasks)
        lines.append(f"  {field:8s} " + "  ".join(f"{k}={v}" for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))))
    for qt in sorted({t["qtype"] for t in tasks}):
        c = Counter(str(t["answer"]) for t in tasks if t["qtype"] == qt)
        lines.append(f"  answers {qt:18s} " + "  ".join(f"{k}:{v}" for k, v in sorted(c.items())))
    return "\n".join(lines)
