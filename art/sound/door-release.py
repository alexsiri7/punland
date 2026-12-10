#!/usr/bin/env python3
"""sfx/door-release — The street door let open from upstairs: a low electric strike hum and
the bolt's clack as it gives (~0.8 s mono one-shot).

    python3 art/sound/door-release.py \
        --out frontend/public/sounds/sfx/door-release.ogg \
        [--preview docs/screenshots/sound/door-release]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(6262)
    dur_s = 0.8
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)

    # The strike's hum: a low, buzzy 50 Hz drone in the door frame.
    start, stop = int(0.02 * SR), int(0.5 * SR)
    d = stop - start
    k = np.arange(d, dtype=np.float64) / SR
    ph = 2 * math.pi * 50.0 * k
    hum = np.sin(ph) + 0.6 * np.sin(2 * ph) + 0.45 * np.sin(3 * ph) + 0.3 * np.sign(np.sin(4 * ph))
    env = np.minimum(1.0, k / 0.01) * np.minimum(1.0, (d / SR - k) / 0.03)
    sig[start:stop] += 0.35 * bandpass(hum * env, 80.0, 1600.0, order=2)

    # The bolt giving: a hard metal clack, and a softer one as the door eases.
    for t0, amp in ((0.5, 0.9), (0.6, 0.35)):
        p = int(t0 * SR)
        c = int(0.07 * SR)
        kc = np.arange(c, dtype=np.float64) / SR
        clack = (
            0.6 * bandpass(rng.standard_normal(c), 900.0, 5200.0, order=2)
            + 0.4 * np.sin(2 * math.pi * 1650.0 * kc)
        ) * np.exp(-kc * 70.0)
        sig[p : p + c] += amp * clack

    sig = lowpass(sig, 7000.0, order=2)
    fade = int(0.08 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/door-release — Street Door Released",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/door-release (a street door let open from upstairs).",
        "frontend/public/sounds/sfx/door-release.ogg",
    )
    print(f"door-release: {build(args.out, args.preview)}")
