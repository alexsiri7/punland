#!/usr/bin/env python3
"""sfx/door — Heavy wooden pub/flat door latch click, brief warm wood creak, and solid
closing thud (~0.75 s mono one-shot).

    python3 art/sound/door.py \
        --out frontend/public/sounds/sfx/door.ogg \
        [--preview docs/screenshots/sound/door]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4097)
    dur_s = 0.75
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)

    # 1) Brass handle / latch click at t = 0.02 s
    p1 = int(0.02 * SR)
    d1 = int(0.06 * SR)
    k1 = np.arange(d1, dtype=np.float64) / SR
    latch = (
        0.55 * bandpass(rng.standard_normal(d1), 1600.0, 4800.0, order=2) * np.exp(-k1 * 95.0)
        + 0.45 * np.sin(2 * math.pi * 2250.0 * k1) * np.exp(-k1 * 80.0)
    )
    sig[p1 : p1 + d1] += latch * 0.45

    # 2) Subtle wooden swing creak (t = 0.12..0.34 s)
    p2 = int(0.12 * SR)
    d2 = int(0.22 * SR)
    k2 = np.arange(d2, dtype=np.float64) / SR
    f_creak = np.linspace(210.0, 290.0, d2) + 22.0 * np.sin(2 * math.pi * 16.0 * k2)
    ph = 2 * math.pi * np.cumsum(f_creak) / SR
    creak_env = np.sin(math.pi * np.linspace(0.0, 1.0, d2)) ** 1.5
    creak = (0.55 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.15 * np.sin(3 * ph)) * creak_env
    sig[p2 : p2 + d2] += bandpass(creak, 180.0, 1200.0, order=2) * 0.18

    # 3) Solid wooden door shut thud + secondary latch settle at t = 0.36 s
    p3 = int(0.36 * SR)
    d3 = int(0.32 * SR)
    k3 = np.arange(d3, dtype=np.float64) / SR
    thud_f = 135.0 * np.exp(-k3 * 16.0) + 52.0
    thud_ph = 2 * math.pi * np.cumsum(thud_f) / SR
    thud = np.sin(thud_ph) * np.exp(-k3 * 22.0) * 0.95
    wood_knock = bandpass(rng.standard_normal(d3), 240.0, 950.0, order=2) * np.exp(-k3 * 36.0) * 0.55
    sig[p3 : p3 + d3] += thud + wood_knock

    sig = lowpass(sig, 5800.0, order=2)
    fade = int(0.06 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/door — Wooden Door Latch & Shut",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/door (wooden door latch and shut one-shot).",
        "frontend/public/sounds/sfx/door.ogg",
    )
    print(f"door: {build(args.out, args.preview)}")
