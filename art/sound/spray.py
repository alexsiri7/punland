#!/usr/bin/env python3
"""sfx/spray — A spray can at work: a quick rattle of the pea inside, then three long, uneven bursts
of paint hissing onto brick (~2.4 s mono one-shot).

    python3 art/sound/spray.py \
        --out frontend/public/sounds/sfx/spray.ogg \
        [--preview docs/screenshots/sound/spray]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args

# When each burst starts and how long it lasts, in seconds.
BURSTS = [(0.5, 0.45), (1.05, 0.3), (1.45, 0.8)]


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(1974)
    n = int(round(2.4 * SR))
    sig = np.zeros(n)

    # 1) The pea in the can: five light metallic clacks, back and forth.
    for i in range(5):
        p = int((0.02 + 0.085 * i) * SR)
        k = np.arange(int(0.05 * SR)) / SR
        f = 2300 if i % 2 == 0 else 1850
        clack = (np.sin(2 * math.pi * f * k) + 0.5 * np.sin(2 * math.pi * f * 1.63 * k)) * np.exp(-k * 110)
        sig[p : p + len(k)] += clack * 0.45

    # 2) The paint: hissing noise that snaps on, wavers with the hand, and chokes off.
    for start, dur in BURSTS:
        p, m = int(start * SR), int(dur * SR)
        u = np.arange(m) / SR
        env = np.clip(u / 0.02, 0, 1) * np.clip((dur - u) / 0.07, 0, 1)
        waver = 0.85 + 0.15 * np.sin(2 * math.pi * 6.0 * u + start * 9)
        noise = rng.standard_normal(m)
        hiss = bandpass(noise, 3200, 9500, order=2) + 0.35 * bandpass(noise, 900, 2600, order=2)
        sig[p : p + m] += hiss * env * waver * 0.7

    sig = lowpass(np.tanh(sig * 1.2), 10500.0, order=2)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/spray — Spray Can Rattle and Hiss",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/spray (spray can one-shot).",
        "frontend/public/sounds/sfx/spray.ogg",
    )
    print(f"spray: {build(args.out, args.preview)}")
