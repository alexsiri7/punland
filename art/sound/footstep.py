#!/usr/bin/env python3
"""sfx/footstep — Soft, unobtrusive single footstep tap for walking/running on pub wood
and pavement (~0.15 s mono one-shot).

    python3 art/sound/footstep.py \
        --out frontend/public/sounds/sfx/footstep.ogg \
        [--preview docs/screenshots/sound/footstep]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, highpass, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4579)
    dur_s = 0.15
    n = int(round(dur_s * SR))
    k = np.arange(n, dtype=np.float64) / SR

    # Soft padded heel/paw thump (warm low-mid pitch drop, gentle wooden floor body)
    f_thud = 78.0 + 72.0 * np.exp(-k * 52.0)
    ph = 2 * math.pi * np.cumsum(f_thud) / SR
    thud = np.sin(ph) * np.exp(-k * 42.0) * 0.85

    # Warm wood-floor tap resonance
    wood = np.sin(2 * math.pi * 245.0 * k) * np.exp(-k * 65.0) * 0.28

    # Gentle soft-sole brush/scuff transient
    scuff = bandpass(rng.standard_normal(n), 650.0, 2400.0, order=2) * np.exp(-k * 58.0) * 0.34

    sig = thud + wood + scuff
    # Smooth 4 ms attack so there's zero harsh click
    att = min(int(0.004 * SR), n)
    sig[:att] *= np.linspace(0.0, 1.0, att)

    sig = highpass(lowpass(sig, 3400.0, order=2), 45.0, order=2)
    fade = int(0.03 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/footstep — Soft Footstep Tap",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/footstep (soft, unobtrusive single footstep tap).",
        "frontend/public/sounds/sfx/footstep.ogg",
    )
    print(f"footstep: {build(args.out, args.preview)}")
