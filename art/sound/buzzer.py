#!/usr/bin/env python3
"""sfx/buzzer — An old flat's door buzzer pressed on the street: a harsh mains buzz through a
tinny speaker grille, a click as the button goes down and up (~1.1 s mono one-shot).

    python3 art/sound/buzzer.py \
        --out frontend/public/sounds/sfx/buzzer.ogg \
        [--preview docs/screenshots/sound/buzzer]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, parse_args


def _click(rng: np.random.Generator, n: int, amp: float) -> np.ndarray:
    k = np.arange(n, dtype=np.float64) / SR
    return amp * bandpass(rng.standard_normal(n), 1800.0, 6000.0, order=2) * np.exp(-k * 160.0)


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(5150)
    dur_s = 1.1
    n = int(round(dur_s * SR))
    sig = np.zeros(n, dtype=np.float64)

    # The button going down.
    cl = int(0.03 * SR)
    sig[int(0.01 * SR) : int(0.01 * SR) + cl] += _click(rng, cl, 0.5)

    # The buzz: a 100 Hz mains rasp, rich in odd harmonics, a little uneven as the contact chatters.
    start, stop = int(0.05 * SR), int(0.92 * SR)
    d = stop - start
    k = np.arange(d, dtype=np.float64) / SR
    wobble = 1.0 + 0.012 * np.sin(2 * math.pi * 7.0 * k)
    phase = 2 * math.pi * np.cumsum(100.0 * wobble) / SR
    square = np.sign(np.sin(phase)) * 0.6 + 0.4 * np.sin(3 * phase)
    chatter = 1.0 - 0.25 * (rng.random(d // 441 + 1).repeat(441)[:d] > 0.85)
    env = np.minimum(1.0, k / 0.012) * np.minimum(1.0, (d / SR - k) / 0.02) * chatter
    buzz = bandpass(square * env, 300.0, 3800.0, order=2)
    sig[start:stop] += 0.8 * buzz

    # The button coming back up.
    up = int(0.94 * SR)
    sig[up : up + cl] += _click(rng, cl, 0.35)

    fade = int(0.05 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/buzzer — Flat Door Buzzer",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/buzzer (a flat's door buzzer one-shot).",
        "frontend/public/sounds/sfx/buzzer.ogg",
    )
    print(f"buzzer: {build(args.out, args.preview)}")
