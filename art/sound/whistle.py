#!/usr/bin/env python3
"""sfx/whistle — A beat officer's pea whistle: a short blast and a long one, the pea rattling it
into a trill, with the breath behind it (~1.2 s mono one-shot).

    python3 art/sound/whistle.py \
        --out frontend/public/sounds/sfx/whistle.ogg \
        [--preview docs/screenshots/sound/whistle]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, parse_args

#: Each blast: when it starts and how long it lasts, in seconds.
BLASTS = ((0.02, 0.16), (0.26, 0.78))


def _blast(rng: np.random.Generator, n: int) -> np.ndarray:
    k = np.arange(n, dtype=np.float64) / SR
    # The pea goes round about 38 times a second: the pitch and the loudness dip each time.
    pea = 0.5 + 0.5 * np.sin(2 * math.pi * 38.0 * k + 0.6 * np.sin(2 * math.pi * 5.0 * k))
    rise = 1.0 - 0.10 * np.exp(-k * 45.0)
    phase = 2 * math.pi * np.cumsum(2350.0 * rise * (1.0 + 0.035 * pea)) / SR
    tone = np.sin(phase) + 0.35 * np.sin(phase * 1.13 + 0.4) + 0.12 * np.sin(2 * phase)
    breath = 0.18 * bandpass(rng.standard_normal(n), 2000.0, 6500.0, order=2)
    env = np.minimum(1.0, k / 0.010) * np.minimum(1.0, (n / SR - k) / 0.045)
    return (tone * (0.45 + 0.55 * pea) + breath) * env


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(999)
    sig = np.zeros(int(round(1.2 * SR)), dtype=np.float64)
    for start, length in BLASTS:
        at, n = int(start * SR), int(length * SR)
        sig[at : at + n] += 0.55 * _blast(rng, n)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/whistle — Beat Officer's Whistle",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/whistle (a beat officer's pea whistle one-shot).",
        "frontend/public/sounds/sfx/whistle.ogg",
    )
    print(f"whistle: {build(args.out, args.preview)}")
