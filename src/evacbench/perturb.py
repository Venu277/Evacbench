"""'noisy' style: scanned-paper look. Geometry is preserved so answers stay valid."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageFilter


def perturb(img: Image.Image, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    h, w = arr.shape[:2]

    arr *= np.array([0.98, 0.955, 0.90], dtype=np.float32)            # warm paper tint
    yy, xx = np.mgrid[0:h, 0:w]
    grad = 1 - 0.10 * (xx / w * rng.uniform(-1, 1) + yy / h * rng.uniform(-1, 1))
    arr *= grad[..., None].astype(np.float32)                          # uneven lighting
    img2 = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    img2 = img2.filter(ImageFilter.GaussianBlur(rng.uniform(0.8, 1.3)))  # soft focus

    arr = np.asarray(img2).astype(np.float32)
    arr += rng.normal(0, rng.uniform(6, 14), arr.shape)                # sensor noise
    img3 = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

    buf = io.BytesIO()                                                 # JPEG artefacts
    img3.save(buf, format="JPEG", quality=int(rng.integers(45, 70)))
    buf.seek(0)
    return Image.open(buf).convert("RGB")
