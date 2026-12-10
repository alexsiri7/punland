#!/usr/bin/env python3
"""sfx/camera-shutter — Three quick camera shots for a band photo: a shutter's snap and the
wind-on whirr after each (~1.3 s mono one-shot).

    python3 art/sound/camera-shutter.py \
        --out frontend/public/sounds/sfx/camera-shutter.ogg \
        [--preview docs/screenshots/sound/camera-shutter]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, parse_args


def _shot(rng: np.random.Generator, n: int) -> np.ndarray:
    out = np.zeros(n, dtype=np.float64)
    # Shutter: two tight clicks (open, close) 25 ms apart.
    for t0, amp in ((0.0, 0.9), (0.025, 0.7)):
        p = int(t0 * SR)
        c = int(0.03 * SR)
        k = np.arange(c, dtype=np.float64) / SR
        out[p : p + c] += amp * bandpass(rng.standard_normal(c), 2500.0, 9000.0, order=2) * np.exp(-k * 140.0)
    # Wind-on: a short motor whirr.
    p = int(0.06 * SR)
    w = int(0.16 * SR)
    k = np.arange(w, dtype=np.float64) / SR
    f = 900.0 + 400.0 * k / (w / SR)
    ph = 2 * math.pi * np.cumsum(f) / SR
    env = np.sin(math.pi * np.linspace(0.0, 1.0, w))
    whirr = 0.5 * np.sign(np.sin(ph)) + 0.5 * bandpass(rng.standard_normal(w), 1500.0, 5000.0, order=2)
    out[p : p + w] += 0.6 * whirr * env
    return out


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(7373)
    dur_s = 1.3
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)
    shot = int(0.25 * SR)
    for t0 in (0.02, 0.38, 0.95):
        p = int(t0 * SR)
        sig[p : p + shot] += _shot(rng, shot)[: n - p]
    fade = int(0.05 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/camera-shutter — Three Camera Shots",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/camera-shutter (three camera shots one-shot).",
        "frontend/public/sounds/sfx/camera-shutter.ogg",
    )
    print(f"camera-shutter: {build(args.out, args.preview)}")
