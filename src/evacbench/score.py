"""Parse model replies and score them against the key (used by the evaluation harness)."""
from __future__ import annotations

import json
import re


def parse_answer(text: str):
    """Extract the 'answer' value from a model reply; None if unparseable."""
    if not text:
        return None
    m = re.search(r"\{[^{}]*\}", text, flags=re.S)
    if m:
        try:
            v = json.loads(m.group(0)).get("answer")
            return _norm(v)
        except (json.JSONDecodeError, AttributeError):
            pass
    m = re.search(r'"?answer"?\s*[:=]\s*"?(yes|no|-?\d+)', text, flags=re.I)
    return _norm(m.group(1)) if m else None


def _norm(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("yes", "no"):
            return s
        if re.fullmatch(r"-?\d+", s):
            return int(s)
    return None


def is_correct(task: dict, pred) -> bool:
    return pred is not None and pred == task["answer"]
