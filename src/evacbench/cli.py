from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import mutation
from . import analyze as _analyze
from . import dashboard as _dashboard
from . import evaluate as _evaluate
from .config import CLUTTER, LOOPS, SIZES, STYLES, factorial_grid
from .layout import Layout
from .pipeline import generate, stats
from .perturb import perturb
from .render import render
from .validate import check_image, check_layout, check_tasks


def cmd_generate(a):
    grid = factorial_grid(
        sizes=[int(x) for x in a.sizes.split(",")] if a.sizes else None,
        styles=a.styles.split(",") if a.styles else None)
    m = generate(Path(a.out), per_cell=a.per_cell, seed=a.seed, grid=grid)
    print(json.dumps({k: m[k] for k in ("n_images", "n_tasks", "n_rejected_candidates")}))


def cmd_validate(a):
    """Re-validate a saved dataset from the PNG files on disk (not from in-memory objects)."""
    from PIL import Image
    d = Path(a.data)
    tasks = [json.loads(l) for l in (d / "tasks.jsonl").read_text().splitlines()]
    by_img = {}
    for t in tasks:
        by_img.setdefault(t["image_id"], []).append(t)
    bad = 0
    for iid, ts in sorted(by_img.items()):
        layout = Layout.from_dict(json.loads((d / "ground_truth" / f"{iid}.json").read_text())["layout"])
        img = Image.open(d / "images" / f"{iid}.png").convert("RGB")
        problems = check_layout(layout) + check_image(img, layout) + check_tasks(img, layout, ts)
        if problems:
            bad += 1
            print(iid, problems[:2])
    print(f"validated {len(by_img)} images / {len(tasks)} tasks: {bad} failing")
    raise SystemExit(1 if bad else 0)


def cmd_mutate(a):
    res = mutation.run(Path(a.data), n=a.n, seed=a.seed)
    print(json.dumps(res, indent=1))
    (Path(a.data) / "mutation_report.json").write_text(json.dumps(res, indent=1))


def cmd_stats(a):
    print(stats(Path(a.data)))


def cmd_evaluate(a):
    for cond in a.conditions.split(","):
        _evaluate.run(Path(a.data), a.model, condition=cond, limit=a.limit, workers=a.workers, sample=a.sample)


def cmd_analyze(a):
    print("wrote", _analyze.report(Path(a.data)))


def cmd_dashboard(a):
    print("wrote", _dashboard.build(Path(a.data)))


def cmd_demo(a):
    out = Path(a.out)
    print("== 1/4 generate ==")
    generate(out, per_cell=1, seed=0, grid=factorial_grid(sizes=[3, 5]))
    print("== 2/4 validate saved PNGs ==")
    try:
        cmd_validate(argparse.Namespace(data=str(out)))
    except SystemExit as e:
        if e.code:
            raise
    print("== 3/4 mutation test ==")
    cmd_mutate(argparse.Namespace(data=str(out), n=20, seed=0))
    print("== 4/4 stats ==")
    cmd_stats(argparse.Namespace(data=str(out)))


def main(argv=None):
    p = argparse.ArgumentParser(prog="evacbench")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate"); g.add_argument("--out", default="data/full")
    g.add_argument("--per-cell", type=int, default=3); g.add_argument("--seed", type=int, default=0)
    g.add_argument("--sizes", default=None, help="e.g. 3,4"); g.add_argument("--styles", default=None)
    g.set_defaults(fn=cmd_generate)
    v = sub.add_parser("validate"); v.add_argument("--data", required=True); v.set_defaults(fn=cmd_validate)
    m = sub.add_parser("mutate"); m.add_argument("--data", required=True)
    m.add_argument("--n", type=int, default=40); m.add_argument("--seed", type=int, default=0)
    m.set_defaults(fn=cmd_mutate)
    s = sub.add_parser("stats"); s.add_argument("--data", required=True); s.set_defaults(fn=cmd_stats)
    e = sub.add_parser("evaluate", help="run a model: --model anthropic:<m> | openai:<m> | gemini:<m> | mock:<kind>")
    e.add_argument("--data", required=True); e.add_argument("--model", required=True)
    e.add_argument("--conditions", default="image", help="comma list of: image,blank,shuffled")
    e.add_argument("--limit", type=int, default=None); e.add_argument("--workers", type=int, default=4)
    e.add_argument("--sample", type=int, default=None, help="random subset of N tasks (good for control conditions)")
    e.set_defaults(fn=cmd_evaluate)
    an = sub.add_parser("analyze"); an.add_argument("--data", required=True); an.set_defaults(fn=cmd_analyze)
    db = sub.add_parser("dashboard", help="build data/<dir>/dashboard.html (offline results viewer)")
    db.add_argument("--data", required=True); db.set_defaults(fn=cmd_dashboard)
    d = sub.add_parser("demo"); d.add_argument("--out", default="data/demo"); d.set_defaults(fn=cmd_demo)
    a = p.parse_args(argv)
    a.fn(a)
