#!/usr/bin/env python3
"""music/dream — The dream: the pub jukebox and high-street busker themes slowed down,
partially reversed, and smeared with ping-pong tape echo and warm wow-and-flutter pitch
wobble (~45 s seamless loop).

    python3 art/sound/dream.py \
        --out frontend/public/sounds/music/dream.ogg \
        [--preview docs/screenshots/sound/dream]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import (
    SR,
    export_sound,
    highpass,
    lowpass,
    make_seamless_loop,
    parse_args,
    render_midi,
    stereo_echo,
    tape_warmth,
)
from lib.melody import build_busker_midi, build_pub_midi

LOOP_SECONDS = 45.0


def _slow_and_wobble(audio: np.ndarray, target_n: int, speed: float, wobble_hz: float, wobble_ms: float) -> np.ndarray:
    """Slow audio by `speed` (<1) with smooth sinusoidal tape wow-and-flutter pitch wobble."""
    src_n = len(audio)
    t = np.arange(target_n, dtype=np.float64) / SR
    # Smooth periodic LFO whose frequency is integer cycles over LOOP_SECONDS so loop stays seamless!
    cycles = max(1, round(wobble_hz * LOOP_SECONDS))
    lfo = (wobble_ms * 0.001 * SR) * np.sin(2.0 * math.pi * cycles * t / LOOP_SECONDS)
    pos = (np.arange(target_n, dtype=np.float64) * speed + lfo) % (src_n - 2)
    i0 = np.floor(pos).astype(np.int64)
    frac = (pos - i0)[:, None]
    return audio[i0] * (1.0 - frac) + audio[i0 + 1] * frac


def build(out_path: str, preview_dir: str | None) -> dict:
    pub_mid, pub_s = build_pub_midi(bars=12, seed=4091)
    busk_mid, busk_s = build_busker_midi(bars=12, seed=4092)

    pub_raw = render_midi(pub_mid, gain=0.70, reverb=True, reverb_room=0.75, reverb_damp=0.30, reverb_level=0.65)
    busk_raw = render_midi(busk_mid, gain=0.72, reverb=True, reverb_room=0.75, reverb_damp=0.30, reverb_level=0.65)

    pub_loop = make_seamless_loop(pub_raw, int(round(pub_s * SR)), xfade_s=0.15)
    busk_loop = make_seamless_loop(busk_raw, int(round(busk_s * SR)), xfade_s=0.15)

    n = int(round(LOOP_SECONDS * SR))
    # Pad extra 4 s for tape-echo tail folding!
    n_ext = n + 4 * SR

    # 1) Slowed, wobbly pub shuffle drifting softly in the background
    pub_slow = _slow_and_wobble(pub_loop, n_ext, speed=0.64, wobble_hz=0.22, wobble_ms=9.0)
    pub_slow = lowpass(pub_slow, 2400.0, order=2)

    # 2) REVERSED & slowed busker ukulele floating in dreamy stereo swells!
    busk_rev = busk_loop[::-1].copy()
    busk_slow = _slow_and_wobble(busk_rev, n_ext, speed=0.60, wobble_hz=0.31, wobble_ms=12.0)
    busk_slow = lowpass(busk_slow, 3000.0, order=2)

    # Slow complementary breathing envelopes (integer cycles over LOOP_SECONDS)
    t_ext = np.arange(n_ext, dtype=np.float64) / SR
    swell_pub = 0.55 + 0.30 * np.sin(2.0 * math.pi * 2.0 * t_ext / LOOP_SECONDS)
    swell_busk = 0.48 + 0.34 * np.cos(2.0 * math.pi * 3.0 * t_ext / LOOP_SECONDS)

    blend = pub_slow * swell_pub[:, None] + busk_slow * swell_busk[:, None]

    # Lush damped ping-pong tape echo smearing the dream phrases across stereo!
    smeared = stereo_echo(blend, delay_l_s=0.47, delay_r_s=0.71, feedback=0.52, wet=0.48, damp_hz=2200.0)
    smeared = stereo_echo(smeared, delay_l_s=0.83, delay_r_s=1.09, feedback=0.40, wet=0.32, damp_hz=1800.0)

    # Seamless tail fold to exact 45.0 s loop
    looped = make_seamless_loop(smeared, n, xfade_s=0.20)
    warm = highpass(tape_warmth(looped, drive=1.25, cutoff_hz=4200.0), 45.0, order=2)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=True,
        title="music/dream — Slowed & Reversed Dream Mix",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/dream (slowed, reversed, echo-smeared dream theme).",
        "frontend/public/sounds/music/dream.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"dream: {metrics}")
