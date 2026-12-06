#!/usr/bin/env python3
"""sfx/coins — Crisp metallic clink-jingle of brass/nickel coins landing in a pocket or
busker's hat (~0.85 s mono one-shot).

    python3 art/sound/coins.py \
        --out frontend/public/sounds/sfx/coins.ogg \
        [--preview docs/screenshots/sound/coins]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, export_sound, parse_args


def _coin_ping(dur: int, f0: float, amp: float) -> np.ndarray:
    k = np.arange(dur, dtype=np.float64) / SR
    # High metallic coin-disc overtones (quick shimmering ring)
    partials = [
        (1.000, 1.00, 12.0),
        (1.585, 0.65, 16.0),
        (2.340, 0.42, 22.0),
        (3.190, 0.25, 28.0),
    ]
    out = np.zeros(dur, dtype=np.float64)
    for ratio, g, dec in partials:
        if f0 * ratio < 0.45 * SR:
            out += g * np.sin(2 * math.pi * (f0 * ratio) * k) * np.exp(-k * dec)
    att = min(int(0.002 * SR), dur)
    out[:att] *= np.linspace(0.0, 1.0, att)
    return out * amp


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4098)
    dur_s = 0.85
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)

    # Cluster of 6 bright coin clinks cascading into a pocket / tin
    hits = [
        (0.015, 3180.0, 0.78),
        (0.068, 3690.0, 0.90),
        (0.115, 2940.0, 0.72),
        (0.175, 4120.0, 0.85),
        (0.245, 3410.0, 0.58),
        (0.320, 3890.0, 0.42),
    ]
    for t0, freq, amp in hits:
        p = int(t0 * SR)
        sig[p:] += _coin_ping(n - p, freq + rng.uniform(-35.0, 35.0), amp)

    fade = int(0.10 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/coins — Metallic Coin Clink",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/coins (metallic coin clink one-shot).",
        "frontend/public/sounds/sfx/coins.ogg",
    )
    print(f"coins: {build(args.out, args.preview)}")
