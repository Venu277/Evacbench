"""Turn raw results into tables, figures and a markdown report."""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from .evaluate import load_tasks
from .questions import QTYPES


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fmt(rows) -> str:
    n = len(rows)
    if n == 0:
        return "–"
    k = sum(r["correct"] for r in rows)
    lo, hi = wilson(k, n)
    return f"{100 * k / n:.0f}% [{100 * lo:.0f}–{100 * hi:.0f}] (n={n})"


def pct(rows) -> float:
    return 100 * sum(r["correct"] for r in rows) / len(rows) if rows else float("nan")


def hopbin(h) -> str:
    return str(h) if h in (1, 2, 3) else ("4-5" if h in (4, 5) else "6+")


def load_results(data_dir: Path):
    """{(model, condition): [row joined with its task]} — the LAST record per task wins (retries)."""
    tasks = {t["task_id"]: t for t in load_tasks(data_dir)}
    out = {}
    for p in sorted((data_dir / "results").glob("*__*.jsonl")):
        model, cond = p.stem.rsplit("__", 1)
        last = {}
        for l in p.read_text().splitlines():
            r = json.loads(l)
            last[r["task_id"]] = r
        out[(model, cond)] = [{**tasks[tid], **r} for tid, r in last.items() if tid in tasks]
    return out


def split_failed(results):
    """API/network failures are not model answers: drop them from accuracy, but count them."""
    ok, failed = {}, {}
    for k, rows in results.items():
        ok[k] = [r for r in rows if not r.get("error")]
        failed[k] = len(rows) - len(ok[k])
    return ok, failed


def majority_baseline(tasks: list[dict]) -> float:
    by_q = defaultdict(list)
    for t in tasks:
        by_q[t["qtype"]].append(str(t["answer"]))
    hits = sum(Counter(v).most_common(1)[0][1] for v in by_q.values())
    return 100 * hits / len(tasks)


def _table(header, rows) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    return "\n".join(out)


def _factor_table(results, models, key, title, levels=None):
    rows_by_model = {m: results[(m, "image")] for m in models}
    lv = levels or sorted({key(r) for rows in rows_by_model.values() for r in rows}, key=str)
    body = [[l] + [fmt([r for r in rows_by_model[m] if key(r) == l]) for m in models] for l in lv]
    return f"### {title}\n\n" + _table([title.split(' by ')[-1]] + models, body)


def error_taxonomy(rows) -> dict:
    c = Counter()
    for r in rows:
        if r["correct"]:
            continue
        if r["pred"] is None:
            c["unparseable / no answer"] += 1
        elif r["answer_type"] == "yesno":
            c["Q3 said 'yes' but truth 'no' (missed a blocking room)" if r["pred"] == "yes"
              else "Q3 said 'no' but truth 'yes' (missed a detour)"] += 1
        else:
            d = r["pred"] - r["answer"]
            tag = {"Q1_count_exits": "exit count", "Q2_count_doorways": "doorway count",
                   "Q4_exit_distance": "path length"}[r["qtype"]]
            c[f"{tag}: {'over' if d > 0 else 'under'}-count" + (" by 1" if abs(d) == 1 else " by 2+")] += 1
    return dict(c.most_common())


def figures(results, models, outdir: Path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    sizes = sorted({r["size"] for m in models for r in results[(m, "image")]})
    fig, axes = plt.subplots(1, len(models), figsize=(4.2 * len(models), 3.6), squeeze=False)
    for ax, m in zip(axes[0], models):
        grid = [[pct([r for r in results[(m, "image")] if r["size"] == s and r["style"] == st]) for st in ("clean", "noisy")]
                for s in sizes]
        im = ax.imshow(grid, vmin=0, vmax=100, cmap="RdYlGn", aspect="auto")
        ax.set_xticks([0, 1], ["clean", "noisy"]); ax.set_yticks(range(len(sizes)), [f"{s}x{s}" for s in sizes])
        ax.set_title(m, fontsize=9)
        for i in range(len(sizes)):
            for j in range(2):
                ax.text(j, i, f"{grid[i][j]:.0f}", ha="center", va="center", fontsize=9)
    fig.suptitle("Accuracy (%) by plan size and image style"); fig.tight_layout()
    p = outdir / "heatmap_size_style.png"; fig.savefig(p, dpi=130); plt.close(fig); paths.append(p)

    fig, ax = plt.subplots(figsize=(6, 3.6))
    bins = ["1", "2", "3", "4-5", "6+"]
    for m in models:
        rows = [r for r in results[(m, "image")] if r["qtype"] == "Q4_exit_distance"]
        ax.plot(bins, [pct([r for r in rows if hopbin(r["hops"]) == b]) for b in bins], marker="o", label=m)
    ax.set_ylim(0, 105); ax.set_xlabel("doorways to the outside (true answer)"); ax.set_ylabel("accuracy (%)")
    ax.set_title("Q4: accuracy vs reasoning depth"); ax.legend(fontsize=7); fig.tight_layout()
    p = outdir / "q4_accuracy_vs_hops.png"; fig.savefig(p, dpi=130); plt.close(fig); paths.append(p)

    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    qts = list(QTYPES); w = 0.8 / len(models)
    for i, m in enumerate(models):
        ax.bar([j + i * w for j in range(len(qts))],
               [pct([r for r in results[(m, "image")] if r["qtype"] == q]) for q in qts], w, label=m)
    ax.set_xticks([j + 0.4 - w / 2 for j in range(len(qts))], [q.split("_", 1)[0] for q in qts])
    ax.set_ylim(0, 105); ax.set_ylabel("accuracy (%)"); ax.set_title("Accuracy by question type"); ax.legend(fontsize=7)
    fig.tight_layout(); p = outdir / "accuracy_by_qtype.png"; fig.savefig(p, dpi=130); plt.close(fig); paths.append(p)
    return paths


def report(data_dir: Path) -> Path:
    data_dir = Path(data_dir)
    results, failed = split_failed(load_results(data_dir))
    models = sorted({m for m, c in results if c == "image"})
    if not models:
        raise SystemExit("no 'image' results found: run `evacbench evaluate` first")
    tasks = load_tasks(data_dir)
    is_mock = any(m.startswith("mock-") for m in models)
    L = ["# EvacBench evaluation report", ""]
    if is_mock:
        L += ["> **WARNING: includes mock models. Their numbers only test the harness and are NOT findings.**", ""]
    L += [f"{len(tasks)} tasks over {len({t['image_id'] for t in tasks})} images. Intervals are 95% Wilson. "
          f"Majority-class baseline (always guess the most common answer per question type): "
          f"{majority_baseline(tasks):.0f}%.", ""]

    # 1. overall + controls
    conds = ["image", "blank", "shuffled"]
    rows = [[m] + [fmt(results[(m, c)]) if (m, c) in results else "not run" for c in conds] for m in models]
    fl = [f"{m} [{c}]: {n}" for (m, c), n in sorted(failed.items()) if n]
    if fl:
        L += ["> **Failed API calls (excluded from accuracy, NOT counted as wrong):** " + "; ".join(fl)
              + ". Re-run `evaluate` to fill them in.", ""]
    L += ["## 1. Overall accuracy and controls", "",
          _table(["model", "real image", "blank image (control)", "shuffled image (control)"], rows), "",
          "Controls near chance show the questions cannot be answered without the *matching* image.", ""]

    # 2. by question type
    L += ["## 2. By question type", ""]
    qrows = [[q, QTYPES[q]] + [fmt([r for r in results[(m, "image")] if r["qtype"] == q]) for m in models] for q in QTYPES]
    L += [_table(["question", "skill"] + models, qrows), ""]

    # 3. perception vs reasoning
    srows = [[s] + [fmt([r for r in results[(m, "image")] if QTYPES[r["qtype"]] == s]) for m in models]
             for s in ("perception", "reasoning")]
    L += ["## 3. Perception (Q1-Q2) vs reasoning (Q3-Q4)", "", _table(["skill"] + models, srows), ""]

    # 4. factors
    L += ["## 4. Effect of each variation factor", ""]
    for key, title in [(lambda r: f"{r['size']}x{r['size']}", "Accuracy by plan size"),
                       (lambda r: r["style"], "Accuracy by image style"),
                       (lambda r: r["loops"], "Accuracy by topology"),
                       (lambda r: r["clutter"], "Accuracy by clutter")]:
        L += [_factor_table(results, models, key, title), ""]

    # 5. depth
    q4 = {m: [r for r in results[(m, "image")] if r["qtype"] == "Q4_exit_distance"] for m in models}
    L += ["## 5. Reasoning depth (Q4: doorways to the outside)", "",
          _table(["true answer"] + models,
                 [[b] + [fmt([r for r in q4[m] if hopbin(r["hops"]) == b]) for m in models] for b in ["1", "2", "3", "4-5", "6+"]]), ""]
    q3 = {m: [r for r in results[(m, "image")] if r["qtype"] == "Q3_avoid_room"] for m in models}
    L += ["Q3 split by the true answer (every Q3 prefers an avoided room that lies on a shortest route, so 'yes' always requires a detour):", "",
          _table(["subset"] + models,
                 [["truth = yes (needs a detour)"] + [fmt([r for r in q3[m] if r["answer"] == "yes"]) for m in models],
                  ["truth = no (room blocks the route)"] + [fmt([r for r in q3[m] if r["answer"] == "no"]) for m in models]]), ""]

    # 6. errors
    L += ["## 6. Error taxonomy (real-image condition)", ""]
    for m in models:
        tax = error_taxonomy(results[(m, "image")])
        L += [f"**{m}**", ""] + ([f"- {k}: {v}" for k, v in tax.items()] or ["- no errors"]) + [""]

    figs = figures(results, models, data_dir / "results" / "figures")
    if figs:
        L += ["## 7. Figures", ""] + [f"![{p.stem}](results/figures/{p.name})" for p in figs] + [""]
    out = data_dir / "report.md"
    out.write_text("\n".join(L))
    return out
