#!/usr/bin/env python3
"""sfx/flush — An old pub toilet flushed hard: lever clunk, a roaring rush of water down the pan,
then a choking gurgle as it swallows more than it should (~2.6 s mono one-shot).

    python3 art/sound/flush.py \
        --out frontend/public/sounds/sfx/flush.ogg \
        [--preview docs/screenshots/sound/flush]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import SR, bandpass, export_sound, lowpass, parse_args


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(7731)
    dur_s = 2.6
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n)

    # 1) Lever clunk: a short metallic knock and the cistern valve thudding open.
    k = t[: int(0.12 * SR)]
    clunk = (np.sin(2 * math.pi * 190 * k) * 0.6 + np.sin(2 * math.pi * 410 * k) * 0.3) * np.exp(-k * 45)
    clunk += bandpass(rng.standard_normal(len(k)), 900, 3500) * np.exp(-k * 90) * 0.5
    sig[: len(k)] += clunk

    # 2) The rush: broadband water noise swelling in, swirling (slow band sweep), then draining away.
    start = int(0.1 * SR)
    m = n - start
    u = np.arange(m) / SR
    env = np.clip(u / 0.25, 0, 1) * np.exp(-np.clip(u - 0.9, 0, None) * 1.6)
    noise = rng.standard_normal(m)
    low = bandpass(noise, 120, 900, order=2)
    high = bandpass(noise, 900, 4800, order=2)
    swirl = 0.55 + 0.45 * np.sin(2 * math.pi * 3.2 * u + 1.3 * np.sin(2 * math.pi * 0.7 * u))
    rush = (low * 1.1 + high * 0.45 * swirl) * env
    sig[start:] += rush * 0.9

    # 3) Gurgle: bubbles pop as the pan chokes (1.4 .. 2.4 s), each a quick pitch-rising blip.
    for i in range(16):
        at = 1.35 + 1.0 * (i / 16) + rng.uniform(-0.03, 0.03)
        p = int(at * SR)
        d = int(rng.uniform(0.035, 0.07) * SR)
        if p + d >= n:
            break
        b = np.arange(d) / SR
        f = rng.uniform(180, 320) * (1 + 3.5 * b / b[-1])
        blip = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.sin(math.pi * b / b[-1]) * 0.55
        sig[p : p + d] += blip * (1.0 - 0.4 * i / 16)

    sig = np.tanh(sig * 1.4)
    sig = lowpass(sig, 7000.0, order=2)
    fade = int(0.25 * SR)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade)
    return export_sound(
        sig,
        out_path,
        kind="sfx",
        loop=False,
        title="sfx/flush — Pub Toilet Flush and Gurgle",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render sfx/flush (toilet flush one-shot).",
        "frontend/public/sounds/sfx/flush.ogg",
    )
    print(f"flush: {build(args.out, args.preview)}")
