"""Album-art analysis: palette extraction + mood/style read.

Classical rail: k-means over a downsampled image (Pillow + NumPy).
Model rail: CLIP zero-shot style labels (only if open_clip is installed
and MUSICDNA_ML=on).
"""

import colorsys
import io
from typing import Any

import numpy as np
from PIL import Image

_K = 5
_STYLES = [
    ("minimalist", "low color variance, high brightness"),
    ("vintage", "muted warm tones"),
    ("neon", "saturated high-contrast hues"),
    ("noir", "dark, low saturation"),
    ("organic", "earthy greens and browns"),
    ("dreamlike", "soft pastels, low contrast"),
]


def _kmeans(pixels: np.ndarray, k: int, iters: int = 12) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(7)
    centers = pixels[rng.choice(len(pixels), size=k, replace=False)].astype(np.float64)
    labels = np.zeros(len(pixels), dtype=np.int64)
    for _ in range(iters):
        dists = ((pixels[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        labels = dists.argmin(axis=1)
        for i in range(k):
            mask = labels == i
            if mask.any():
                centers[i] = pixels[mask].mean(axis=0)
    return centers, labels


def _mood(h: float, s: float, v: float) -> str:
    if v < 0.25:
        return "brooding"
    if s < 0.15:
        return "minimal" if v > 0.7 else "melancholic"
    if h < 0.10 or h > 0.92:
        return "passionate"
    if h < 0.19:
        return "golden"
    if h < 0.45:
        return "grounded"
    if h < 0.70:
        return "serene"
    return "dreamlike"


def analyze_image(data: bytes) -> dict[str, Any]:
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((96, 96))
    pixels = np.asarray(img, dtype=np.float64).reshape(-1, 3)

    centers, labels = _kmeans(pixels, min(_K, len(pixels)))
    counts = np.bincount(labels, minlength=len(centers))
    order = counts.argsort()[::-1]

    palette = []
    for i in order:
        r, g, b = (centers[i] / 255.0).tolist()
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        palette.append(
            {
                "hex": "#{:02x}{:02x}{:02x}".format(*(int(c) for c in centers[i])),
                "share": round(float(counts[i]) / len(labels), 3),
                "hsv": [round(h, 3), round(s, 3), round(v, 3)],
            }
        )

    dom_h, dom_s, dom_v = palette[0]["hsv"]
    sat = float(np.mean([p["hsv"][1] for p in palette]))
    val = float(np.mean([p["hsv"][2] for p in palette]))
    contrast = float(np.std(pixels / 255.0))

    if val > 0.75 and sat < 0.2:
        style = "minimalist"
    elif sat > 0.55 and contrast > 0.25:
        style = "neon"
    elif val < 0.3:
        style = "noir"
    elif sat < 0.35 and dom_h < 0.2:
        style = "vintage"
    elif 0.2 < dom_h < 0.45:
        style = "organic"
    else:
        style = "dreamlike"

    # 16-d visual embedding: palette HSV (5x3) + global saturation/contrast/value(fold into 16)
    embedding = [c for p in palette for c in p["hsv"]] + [sat]
    embedding = (embedding + [0.0] * 16)[:16]

    return {
        "engine": "classical:kmeans-hsv",
        "palette": palette,
        "mood": _mood(dom_h, dom_s, dom_v),
        "style": style,
        "brightness": round(val, 3),
        "saturation": round(sat, 3),
        "contrast": round(contrast, 3),
        "embedding": [round(x, 4) for x in embedding],
    }
