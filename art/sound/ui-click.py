#!/usr/bin/env python3
"""sfx/ui-click — Crisp, subtle wooden/satchel click for opening the bag or toggling UI
controls (~0.13 s mono one-shot, cosy indie-dusk feel).

    python3 art/sound/ui-click.py \
        --out frontend/public/sounds/sfx/ui-click.ogg \
        [--preview docs/screenshots/sound/ui-click]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, highpass, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4580)
    dur_s = 0.13
    n = int(round(dur_s * SR))
    k = np.arange(n, dtype=np.float64) / SR

    # Tactile wooden-toggle / satchel-clasp resonant pop (gentle downward micro-glide)
    f_pop = 380.0 + 210.0 * np.exp(-k * 75.0)
    ph = 2 * math.pi * np.cumsum(f_pop) / SR
    pop = (0.72 * np.sin(ph) + 0.28 * np.sin(2.0 * ph)) * np.exp(-k * 58.0) * 0.78

    # Delicate brass/leather snap transient
    snap = bandpass(rng.standard_normal(n), 1800.0, 4800.0, order=2) * np.exp(-k * 135.0) * 0.42

    # Tiny warm follow-up settle click 18 ms later (like a satchel flap clicking into place)
    settle = np.zeros(n, dtype=np.float64)
    off = int(0.018 * SR)
    k2 = k[: n - off]
    settle[off:] = np.sin(2 * math.pi * 640.0 * k2) * np.exp(-k2 * 92.0) * 0.24

    sig = pop + snap + settle
    att = min(int(0.002 * SR), n)
    sig[:att] *= np.linspace(0.0, 1.0, att)

    sig = highpass(lowpass(sig, 6200.0, order=2), 70.0, order=2)
    fade = int(0.025 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/ui-click — Wooden Satchel UI Click",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/ui-click (crisp subtle wooden/satchel UI click).",
        "frontend/public/sounds/sfx/ui-click.ogg",
    )
    print(f"ui-click: {build(args.out, args.preview)}")
