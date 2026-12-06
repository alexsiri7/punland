#!/usr/bin/env python3
"""sfx/string-snap — Taut guitar string snapping under tension: sharp metallic whip-crack,
rapid downward pitch-drop twang, and brief hollow acoustic body rattle (~0.80 s mono one-shot).

    python3 art/sound/string-snap.py \
        --out frontend/public/sounds/sfx/string-snap.ogg \
        [--preview docs/screenshots/sound/string-snap]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4099)
    dur_s = 0.80
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR

    # 1) Brief taut plucked E4 (329.6 Hz) just before the snap (0.00..0.065 s)
    pre_n = int(0.075 * SR)
    k_pre = np.arange(pre_n, dtype=np.float64) / SR
    pre_f = np.linspace(330.0, 372.0, pre_n)  # pulling sharp right before breaking!
    pre_ph = 2 * math.pi * np.cumsum(pre_f) / SR
    pre = (0.65 * np.sin(pre_ph) + 0.35 * np.sin(2 * pre_ph) + 0.2 * np.sin(3 * pre_ph)) * np.exp(-k_pre * 8.0) * 0.40

    # 2) SNAP! Sharp whip-crack transient + loose-string downward pitch plunge at t = 0.065 s
    p_snap = int(0.065 * SR)
    d_snap = n - p_snap
    k = np.arange(d_snap, dtype=np.float64) / SR

    # Metallic whip-crack impulse
    crack = bandpass(rng.standard_normal(d_snap), 1400.0, 7200.0, order=2) * np.exp(-k * 120.0) * 1.15

    # Snapped loose wire whipping downward in pitch (460 Hz -> 85 Hz in 0.25 s!)
    f_twang = 85.0 + 375.0 * np.exp(-k * 11.5)
    ph_twang = 2 * math.pi * np.cumsum(f_twang) / SR
    twang = (
        0.55 * np.sin(ph_twang)
        + 0.35 * np.sin(2.03 * ph_twang)
        + 0.25 * np.sin(3.11 * ph_twang)
        + 0.15 * np.sin(4.25 * ph_twang)
    ) * np.exp(-k * 7.5) * 0.72

    # Hollow wooden guitar-body thump + brief fret-buzz rattle
    body_thump = np.sin(2 * math.pi * 118.0 * k) * np.exp(-k * 24.0) * 0.45
    rattle = bandpass(rng.standard_normal(d_snap), 2200.0, 5600.0, order=2) * np.exp(-k * 18.0) * (0.20 * np.abs(np.sin(2 * math.pi * 34.0 * k)))

    sig = np.zeros(n, dtype=np.float64)
    sig[:pre_n] += pre * 1.1
    sig[p_snap:] += np.tanh(crack * 1.3) * 0.62 + twang * 1.35 + body_thump * 0.9 + rattle * 1.2
    sig = np.tanh(sig * 1.8)

    sig = lowpass(sig, 8800.0, order=2)
    fade = int(0.08 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/string-snap — Snapped Guitar String Twang",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/string-snap (snapped guitar string one-shot).",
        "frontend/public/sounds/sfx/string-snap.ogg",
    )
    print(f"string-snap: {build(args.out, args.preview)}")
