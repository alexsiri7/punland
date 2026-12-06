#!/usr/bin/env python3
"""sfx/pickup — Warm wooden acoustic-marimba / plucked-string two-note rising item pickup
chime (~0.55 s mono one-shot, indie-dusk friendly, not arcade-beepy).

    python3 art/sound/pickup.py \
        --out frontend/public/sounds/sfx/pickup.ogg \
        [--preview docs/screenshots/sound/pickup]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, export_sound, lowpass, parse_args


def _warm_pluck(dur: int, freq: float, amp: float) -> np.ndarray:
    k = np.arange(dur, dtype=np.float64) / SR
    # Warm wooden marimba / nylon pluck timbre (fundamental + warm 2nd + soft 3rd)
    tone = (
        0.72 * np.sin(2 * math.pi * freq * k) * np.exp(-k * 7.5)
        + 0.22 * np.sin(2 * math.pi * (freq * 2.0) * k) * np.exp(-k * 14.0)
        + 0.08 * np.sin(2 * math.pi * (freq * 3.0) * k) * np.exp(-k * 24.0)
    )
    att = min(int(0.005 * SR), dur)
    tone[:att] *= np.linspace(0.0, 1.0, att)
    return tone * amp


def build(out_path: str, preview_dir: str | None) -> dict:
    dur_s = 0.55
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)

    # Warm rising fifth-to-octave triad sparkle (C5 -> G5 -> C6)
    notes = [(0.010, 523.25, 0.72), (0.085, 783.99, 0.85), (0.160, 1046.50, 0.78)]
    for t0, freq, amp in notes:
        p = int(t0 * SR)
        sig[p:] += _warm_pluck(n - p, freq, amp)

    sig = lowpass(sig, 6500.0, order=2)
    fade = int(0.07 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/pickup — Warm Item Pickup Chime",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/pickup (warm item pickup chime one-shot).",
        "frontend/public/sounds/sfx/pickup.ogg",
    )
    print(f"pickup: {build(args.out, args.preview)}")
