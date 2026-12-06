#!/usr/bin/env python3
"""sfx/crowd-cheer — Warm pub/basement crowd cheer and applause burst (~2.4 s mono one-shot).

    python3 art/sound/crowd-cheer.py \
        --out frontend/public/sounds/sfx/crowd-cheer.ogg \
        [--preview docs/screenshots/sound/crowd-cheer]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args, pink_noise


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4095)
    dur_s = 2.4
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # Swelling cheer envelope (fast rise, warm sustain, smooth tail)
    env = (1.0 - np.exp(-t * 7.5)) * np.exp(-np.maximum(0.0, t - 0.85) * 2.1)

    # Multi-formant vocal roar ("YEEEAAAH!")
    roar = (
        0.50 * bandpass(pink_noise(rng, n), 360.0, 920.0, order=2)
        + 0.38 * bandpass(pink_noise(rng, n), 950.0, 2100.0, order=2)
        + 0.22 * bandpass(pink_noise(rng, n), 2100.0, 3800.0, order=2)
    ) * env

    # Layered enthusiastic hand claps
    claps = np.zeros(n, dtype=np.float64)
    for _ in range(110):
        pos = int(rng.uniform(0.04, 1.95) * SR)
        cd = int(0.045 * SR)
        if pos + cd >= n:
            continue
        k = np.arange(cd, dtype=np.float64) / SR
        c_env = np.exp(-k * 65.0)
        clap = bandpass(rng.standard_normal(cd), 850.0, 3200.0, order=2) * c_env
        claps[pos : pos + cd] += clap * rng.uniform(0.18, 0.42) * env[pos]

    # Two joyful rising "woo!" vocal swoops buried subtly in the cheer
    woos = np.zeros(n, dtype=np.float64)
    for w_start, f0, f1 in ((0.18, 520.0, 860.0), (0.55, 620.0, 980.0)):
        pos = int(w_start * SR)
        wd = int(0.55 * SR)
        k = np.arange(wd, dtype=np.float64) / SR
        freq = f0 + (f1 - f0) * np.sin(math.pi * 0.65 * k / 0.55)
        ph = 2 * math.pi * np.cumsum(freq) / SR
        w_env = np.sin(math.pi * np.linspace(0.0, 1.0, wd)) ** 1.3
        woos[pos : pos + wd] += (0.7 * np.sin(ph) + 0.3 * np.sin(2 * ph)) * w_env * 0.08

    sig = lowpass(roar * 0.85 + claps * 0.55 + woos, 7200.0, order=2)
    fade = int(0.25 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/crowd-cheer — Crowd Cheer & Applause",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/crowd-cheer (pub/basement crowd cheer one-shot).",
        "frontend/public/sounds/sfx/crowd-cheer.ogg",
    )
    print(f"crowd-cheer: {build(args.out, args.preview)}")
