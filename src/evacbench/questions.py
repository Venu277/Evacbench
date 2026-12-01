"""Question templates. Answers come from the Plan (graph) only."""
from __future__ import annotations

import random

from .solve import Plan

CONTEXT = (
    "The image is a floor plan. Thick dark lines are walls and each room has a label such as R7. "
    "A gap in a wall between two rooms is a doorway you can walk through. "
    "A gap in the outer wall, marked EXIT with an arrow, is a door to the outside. "
    "You can only move between rooms through doorways (no diagonal moves). "
    "Ignore the small gray furniture shapes."
)
FORMAT = 'Reply with JSON only, like {"answer": 3}. Use an integer, or "yes"/"no" for yes/no questions.'

QTYPES = {
    "Q1_count_exits": "perception",
    "Q2_count_doorways": "perception",
    "Q3_avoid_room": "reasoning",
    "Q4_exit_distance": "reasoning",
}


def build_prompt(task: dict) -> str:
    return f"{CONTEXT}\n\nQuestion: {task['question']}\n{FORMAT}"


def _pick_by_group(rng, rooms, key):
    """Pick uniformly over distinct key values, then a room -> flat spread of difficulty."""
    groups: dict[int, list[str]] = {}
    for r in rooms:
        groups.setdefault(key(r), []).append(r)
    k = rng.choice(sorted(groups))
    return rng.choice(groups[k])


def make_tasks(plan: Plan, rng: random.Random, meta: dict, image_id: str) -> list[dict]:
    rooms = sorted(plan.adj)
    base = {"image": f"images/{image_id}.png", "image_id": image_id, **meta}
    tasks = []

    tasks.append({**base, "qtype": "Q1_count_exits",
                  "question": "How many exits to the outside does this building have?",
                  "answer": plan.n_exits(), "answer_type": "int", "hops": None})

    x = _pick_by_group(rng, rooms, plan.n_doorways)
    tasks.append({**base, "qtype": "Q2_count_doorways",
                  "question": f"How many doorways does room {x} have, counting doorways to neighbouring "
                              f"rooms and exits to the outside?",
                  "answer": plan.n_doorways(x), "answer_type": "int", "hops": None})

    # Q3: prefer triples where Z lies on a shortest route (otherwise the question is trivial);
    # try to hit a randomly chosen yes/no target to keep the answer distribution balanced.
    want = rng.choice(["yes", "no"])
    best = None
    for _ in range(300):
        a, b, z = rng.sample(rooms, 3)
        d = plan.distance(a, b)
        on_path = d >= 0 and (plan.distance(a, z) + plan.distance(z, b) == d)
        ans = "yes" if plan.can_reach_avoiding(a, b, z) else "no"
        cand = (a, b, z, ans, d, on_path)
        if on_path and ans == want:
            best = cand
            break
        if on_path and best is None:
            best = cand
        if best is None and ans == want:
            best = cand
    a, b, z, ans, d, on_path = best
    tasks.append({**base, "qtype": "Q3_avoid_room",
                  "question": f"Starting in room {a}, can you reach room {b} without ever entering room {z}? "
                              f"Leaving the building is not allowed.",
                  "answer": ans, "answer_type": "yesno", "hops": d, "z_on_shortest_path": on_path})

    x = _pick_by_group(rng, rooms, plan.hops_to_outside)
    tasks.append({**base, "qtype": "Q4_exit_distance",
                  "question": f"What is the minimum number of doorways you must pass through to get from room "
                              f"{x} to the outside? Count the final exit door.",
                  "answer": plan.hops_to_outside(x), "answer_type": "int", "hops": plan.hops_to_outside(x)})
    for i, t in enumerate(tasks):
        t["task_id"] = f"{image_id}_q{i + 1}"
    return tasks
