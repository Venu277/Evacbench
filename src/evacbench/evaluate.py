"""Run a model over the tasks. Results are appended to results/<model>__<condition>.jsonl (resumable).

Conditions
  image     : the real floor plan (the actual evaluation)
  blank     : a white image of the same size  -> accuracy should fall to chance (tasks need the image)
  shuffled  : the floor plan of a DIFFERENT task -> should also fall to chance (image must match the question)
"""
from __future__ import annotations

import io
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from .adapters import AdapterError, make_adapter
from .questions import build_prompt
from .score import is_correct, parse_answer

CONDITIONS = ("image", "blank", "shuffled")


def load_tasks(data_dir: Path) -> list[dict]:
    return [json.loads(l) for l in (Path(data_dir) / "tasks.jsonl").read_text().splitlines()]


def _png_for(task: dict, data_dir: Path, condition: str, all_tasks: list[dict]) -> bytes:
    path = data_dir / task["image"]
    if condition == "image":
        return path.read_bytes()
    if condition == "blank":
        w, h = Image.open(path).size
        buf = io.BytesIO()
        Image.new("RGB", (w, h), (255, 255, 255)).save(buf, format="PNG")
        return buf.getvalue()
    if condition == "shuffled":
        rng = random.Random(task["task_id"])
        others = [t for t in all_tasks if t["image_id"] != task["image_id"] and t["size"] == task["size"]]
        return (data_dir / rng.choice(others)["image"]).read_bytes()
    raise ValueError(condition)


def result_path(data_dir: Path, model_name: str, condition: str) -> Path:
    d = Path(data_dir) / "results"
    d.mkdir(exist_ok=True)
    return d / f"{model_name.replace('/', '_')}__{condition}.jsonl"


def run(data_dir: Path, model_spec: str, condition: str = "image", limit: int | None = None,
        workers: int = 4, max_tokens: int = 1024, sample: int | None = None, log=print) -> Path:
    data_dir = Path(data_dir)
    adapter = make_adapter(model_spec, max_tokens)
    tasks = load_tasks(data_dir)
    todo_all = tasks[:limit] if limit else tasks
    if sample and sample < len(tasks):   # deterministic random subset covering all sizes/styles
        keep = set(random.Random(0).sample([t["task_id"] for t in tasks], sample))
        todo_all = [t for t in tasks if t["task_id"] in keep]
    out = result_path(data_dir, adapter.name, condition)

    done = set()
    if out.exists():
        for l in out.read_text().splitlines():
            r = json.loads(l)
            if not r.get("error"):
                done.add(r["task_id"])
    todo = [t for t in todo_all if t["task_id"] not in done]
    log(f"{adapter.name} [{condition}]: {len(todo)} to run, {len(done)} cached -> {out.name}")

    def work(t):
        t0 = time.time()
        try:
            raw = adapter.ask(_png_for(t, data_dir, condition, tasks), build_prompt(t), task=t)
            pred = parse_answer(raw)
            return {"task_id": t["task_id"], "raw": raw, "pred": pred,
                    "correct": is_correct(t, pred), "latency_s": round(time.time() - t0, 2), "error": None}
        except AdapterError as e:
            return {"task_id": t["task_id"], "raw": "", "pred": None, "correct": False,
                    "latency_s": round(time.time() - t0, 2), "error": str(e)}

    n_err = 0
    with ThreadPoolExecutor(max_workers=workers) as ex, open(out, "a") as f:
        for i, r in enumerate(ex.map(work, todo), 1):
            f.write(json.dumps(r) + "\n")
            f.flush()
            n_err += bool(r["error"])
            if i % 25 == 0:
                log(f"  {i}/{len(todo)}  errors so far: {n_err}")
    if n_err:
        log(f"  WARNING: {n_err} calls failed; see 'error' in {out.name}. Re-run to retry only those.")
    return out
