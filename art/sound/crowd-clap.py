#!/usr/bin/env python3
"""sfx/crowd-clap — Warm small-venue crowd applause / polite pub clapping (~1.8 s mono one-shot).

    python3 art/sound/crowd-clap.py \
        --out frontend/public/sounds/sfx/crowd-clap.ogg \
        [--preview docs/screenshots/sound/crowd-clap]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4096)
    dur_s = 1.85
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    env = (1.0 - np.exp(-t * 10.0)) * np.exp(-np.maximum(0.0, t - 0.65) * 2.4)

    sig = np.zeros(n, dtype=np.float64)
    # 12 individual clappers clapping at slightly different tempos (~3.5-4.8 Hz)
    for _ in range(12):
        period = rng.uniform(0.20, 0.29)
        t_c = rng.uniform(0.01, 0.16)
        f_lo = rng.uniform(700.0, 1250.0)
        f_hi = f_lo + rng.uniform(1600.0, 2600.0)
        while t_c < dur_s - 0.12:
            pos = int(t_c * SR)
            cd = int(0.055 * SR)
            if pos + cd >= n:
                break
            k = np.arange(cd, dtype=np.float64) / SR
            # Double-slap palm resonance + quick decay
            c_env = np.exp(-k * 75.0) + 0.35 * np.exp(-np.maximum(0.0, k - 0.008) * 95.0) * (k >= 0.008)
            clap = bandpass(rng.standard_normal(cd), f_lo, f_hi, order=2) * c_env
            sig[pos : pos + cd] += clap * rng.uniform(0.25, 0.55) * env[pos]
            t_c += period * rng.uniform(0.92, 1.08)

    sig = lowpass(sig, 7500.0, order=2)
    fade = int(0.22 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/crowd-clap — Small-Venue Applause",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/crowd-clap (small-venue applause one-shot).",
        "frontend/public/sounds/sfx/crowd-clap.ogg",
    )
    print(f"crowd-clap: {build(args.out, args.preview)}")
