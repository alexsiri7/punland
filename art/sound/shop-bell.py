#!/usr/bin/env python3
"""sfx/shop-bell — Classic brass music-shop door / counter bell: crisp twin chime strikes
with warm metallic overtones ringing out cleanly (~1.45 s mono one-shot).

    python3 art/sound/shop-bell.py \
        --out frontend/public/sounds/sfx/shop-bell.ogg \
        [--preview docs/screenshots/sound/shop-bell]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, export_sound, parse_args


def _bell_strike(dur: int, f0: float, amp: float) -> np.ndarray:
    k = np.arange(dur, dtype=np.float64) / SR
    # Brass shop-bell partials (slightly inharmonic metallic ring)
    partials = [
        (1.000, 1.00, 3.2),
        (2.008, 0.55, 5.1),
        (2.756, 0.36, 7.4),
        (4.072, 0.22, 10.5),
        (5.404, 0.12, 14.0),
    ]
    out = np.zeros(dur, dtype=np.float64)
    for ratio, gain, decay in partials:
        out += gain * np.sin(2 * math.pi * (f0 * ratio) * k) * np.exp(-k * decay)
    # Tiny metallic clapper transient
    att = min(int(0.003 * SR), dur)
    out[:att] *= np.linspace(0.0, 1.0, att)
    return out * amp


def build(out_path: str, preview_dir: str | None) -> dict:
    dur_s = 1.45
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)

    # Classic "ding-ding!" twin spring-mounted shop door bell (D6 + slight shimmer bounce)
    strikes = [(0.015, 1174.66, 0.85), (0.145, 1182.0, 0.65)]
    for t0, freq, amp in strikes:
        p = int(t0 * SR)
        sig[p:] += _bell_strike(n - p, freq, amp)

    fade = int(0.14 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/shop-bell — Brass Shop Door Bell",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/shop-bell (brass music-shop door bell one-shot).",
        "frontend/public/sounds/sfx/shop-bell.ogg",
    )
    print(f"shop-bell: {build(args.out, args.preview)}")
