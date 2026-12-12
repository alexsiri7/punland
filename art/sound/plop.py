#!/usr/bin/env python3
"""sfx/plop — A soft, wet-ish cartoon "plop": an egg dropping out of a hen onto straw
(~0.5 s mono one-shot). A quick downward pitch-bent bubble pop, a soft thud under it,
and a tiny straw rustle.

    python3 art/sound/plop.py \
        --out frontend/public/sounds/sfx/plop.ogg \
        [--preview docs/screenshots/sound/plop]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, export_sound, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    dur_s = 0.5
    n = int(round(dur_s * SR))
    k = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(7)

    # The "plop": a sine whose pitch falls fast (bubble pop), short and round.
    f0, f1 = 620.0, 180.0
    freq = f1 + (f0 - f1) * np.exp(-k * 38.0)
    phase = 2 * math.pi * np.cumsum(freq) / SR
    pop = np.sin(phase) * np.exp(-k * 22.0)
    att = int(0.003 * SR)
    pop[:att] *= np.linspace(0.0, 1.0, att)

    # A soft thud as it lands, just after.
    t_land = int(0.035 * SR)
    kk = k[: n - t_land]
    thud = np.zeros(n)
    thud[t_land:] = 0.55 * np.sin(2 * math.pi * 95.0 * kk) * np.exp(-kk * 30.0)

    # A whisper of straw.
    straw = np.zeros(n)
    straw[t_land:] = rng.standard_normal(n - t_land) * np.exp(-kk * 45.0) * 0.08
    straw = lowpass(straw, 3500.0, order=2)

    sig = 0.9 * pop + thud + straw
    sig = lowpass(sig, 5000.0, order=2)
    fade = int(0.05 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/plop — Egg Plop",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/plop (an egg plopping onto straw).",
        "frontend/public/sounds/sfx/plop.ogg",
    )
    print(f"plop: {build(args.out, args.preview)}")
