"""Model adapters. Real adapters use plain HTTPS (urllib) so no SDKs are required.

Spec format:  anthropic:<model> | openai:<model> | groq:<model> | gemini:<model> | mock:<kind>
Keys come from env vars: ANTHROPIC_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, GEMINI_API_KEY.

NOTE: the real adapters follow each vendor's documented REST format but could not be exercised
against live endpoints while this was written (no network in the build sandbox). Run
`evacbench evaluate --limit 3` first to confirm your keys/model names work.
"""
from __future__ import annotations

import base64
import io
import json
import os
import random
import re
import time
import urllib.error
import urllib.request



class AdapterError(RuntimeError):
    pass


def _wait_seconds(msg: str):
    """Parse 'try again in 17.9s' / 'retry in 11h3m45.5s' from a rate-limit message; None if absent."""
    m = re.search(r"(?:try again|retry) in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", msg, flags=re.I)
    if not m:
        return None
    h, mi, sec = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(sec)


def _post(url: str, headers: dict, body: dict, retries: int = 6, timeout: int = 120) -> dict:
    data = json.dumps(body).encode()
    for i in range(retries):
        req = urllib.request.Request(url, data=data, headers={"content-type": "application/json", "user-agent": "evacbench/0.1", **headers})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:600]
            if e.code in (429, 500, 502, 503, 529) and i < retries - 1:
                wait = _wait_seconds(msg) if e.code == 429 else None
                if wait is not None and wait > 90:      # daily-style limit: retrying now is pointless
                    raise AdapterError(f"HTTP {e.code} (limit resets in {wait / 3600:.1f} h): {msg[:300]}")
                time.sleep(wait + 1 if wait is not None else min(2 ** i * 2, 30))
                continue
            raise AdapterError(f"HTTP {e.code}: {msg[:300]}")
        except (urllib.error.URLError, TimeoutError) as e:
            if i < retries - 1:
                time.sleep(2 ** i)
                continue
            raise AdapterError(f"network error: {e}")
    raise AdapterError("retries exhausted")


def _key(var: str) -> str:
    k = os.environ.get(var)
    if not k:
        raise AdapterError(f"environment variable {var} is not set")
    return k


class Anthropic:
    def __init__(self, model: str, max_tokens: int = 1024):
        self.name, self.model, self.max_tokens = f"anthropic-{model}", model, max_tokens

    def ask(self, png: bytes, prompt: str, task=None) -> str:
        body = {"model": self.model, "max_tokens": self.max_tokens, "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                          "data": base64.b64encode(png).decode()}},
            {"type": "text", "text": prompt}]}]}
        out = _post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": _key("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}, body)
        return "".join(b.get("text", "") for b in out.get("content", []))


class OpenAI:
    """OpenAI chat-completions format. Groq uses the same format at a different URL."""
    url, key_var, prefix = "https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY", "openai"

    def __init__(self, model: str, max_tokens: int = 1024):
        self.name, self.model, self.max_tokens = f"{self.prefix}-{model}", model, max_tokens

    def ask(self, png: bytes, prompt: str, task=None) -> str:
        url = "data:image/png;base64," + base64.b64encode(png).decode()
        body = {"model": self.model, "max_completion_tokens": self.max_tokens, "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": url}}]}]}
        out = _post(self.url, {"authorization": f"Bearer {_key(self.key_var)}"}, body)
        return out["choices"][0]["message"].get("content") or ""


class Groq(OpenAI):
    url, key_var, prefix = "https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY", "groq"


class Gemini:
    def __init__(self, model: str, max_tokens: int = 1024):
        self.name, self.model, self.max_tokens = f"gemini-{model}", model, max_tokens

    def ask(self, png: bytes, prompt: str, task=None) -> str:
        body = {"contents": [{"parts": [{"text": prompt},
                                         {"inline_data": {"mime_type": "image/png",
                                                          "data": base64.b64encode(png).decode()}}]}],
                "generationConfig": {"temperature": 0, "maxOutputTokens": self.max_tokens}}
        out = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                    {"x-goog-api-key": _key("GEMINI_API_KEY")}, body)
        parts = out["candidates"][0]["content"].get("parts", [])
        return "".join(p.get("text", "") for p in parts)


class Mock:
    """Offline stand-ins used ONLY to test the harness/analysis. Their numbers are not findings.

    oracle    : reads the key (must score 100%)
    random    : guesses uniformly
    degrading : right with probability that falls with plan size, always guesses on a blank image
    """
    def __init__(self, kind: str):
        self.kind, self.name = kind, f"mock-{kind}"
        self.rng = random.Random(0)

    @staticmethod
    def _blank(png: bytes) -> bool:
        from PIL import Image
        lo, hi = Image.open(io.BytesIO(png)).convert("L").getextrema()
        return hi - lo < 20

    def _guess(self, task):
        if task["answer_type"] == "yesno":
            return self.rng.choice(["yes", "no"])
        return self.rng.randint(1, 4)

    def ask(self, png: bytes, prompt: str, task=None) -> str:
        if self.kind == "oracle":
            ans = task["answer"]
        elif self.kind == "random" or self._blank(png):
            ans = self._guess(task)
        elif self.kind == "degrading":
            p = {3: 0.97, 4: 0.9, 5: 0.75, 6: 0.55}[task["size"]] - (0.1 if task["style"] == "noisy" else 0)
            ans = task["answer"] if self.rng.random() < p else self._guess(task)
        else:
            raise AdapterError(f"unknown mock kind {self.kind}")
        return json.dumps({"answer": ans})


def make_adapter(spec: str, max_tokens: int = 1024):
    vendor, _, model = spec.partition(":")
    if vendor == "mock":
        return Mock(model or "oracle")
    if vendor == "anthropic":
        return Anthropic(model, max_tokens)
    if vendor == "openai":
        return OpenAI(model, max_tokens)
    if vendor == "groq":
        return Groq(model, max_tokens)
    if vendor == "gemini":
        return Gemini(model, max_tokens)
    raise AdapterError(f"unknown model spec {spec!r} (use anthropic:<m>, openai:<m>, groq:<m>, gemini:<m>, mock:<kind>)")
