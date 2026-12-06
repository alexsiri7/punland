#!/usr/bin/env python3
"""ambience/kitchen — Cozy pub kitchen ambience: simmering stockpot & stove sizzle, warm
extractor room hum, gentle pot/saucer clatter, and soft sink drips (~32 s seamless loop).

    python3 art/sound/kitchen.py \
        --out frontend/public/sounds/ambience/kitchen.ogg \
        [--preview docs/screenshots/sound/kitchen]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import (
    SR,
    bandpass,
    export_sound,
    highpass,
    lowpass,
    make_seamless_loop,
    parse_args,
    pink_noise,
    stereo_echo,
)

LOOP_SECONDS = 32.0


def _synth_kitchen_bed(rng: np.random.Generator, n: int) -> np.ndarray:
    """Warm kitchen extractor hum + gentle simmering stove sizzle panned left."""
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float64)

    # Warm extractor fan & distant pub low-end room tone
    hum_f1 = round(50.0 * LOOP_SECONDS) / LOOP_SECONDS
    hum_f2 = round(100.0 * LOOP_SECONDS) / LOOP_SECONDS
    fan = (
        0.50 * np.sin(2 * math.pi * hum_f1 * t)
        + 0.30 * np.sin(2 * math.pi * hum_f2 * t + 0.6)
    ) * 0.065
    room_l = lowpass(pink_noise(rng, n), 280.0, order=2) * 0.16
    room_r = lowpass(pink_noise(rng, n), 280.0, order=2) * 0.16
    out[:, 0] += fan + room_l
    out[:, 1] += fan * 0.92 + room_r

    # Continuous cozy pan sizzle / simmering broth (panned slightly left toward stove)
    sizzle_mod = (
        0.65
        + 0.20 * np.sin(2 * math.pi * 7.0 * t / LOOP_SECONDS)
        + 0.15 * np.sin(2 * math.pi * 19.0 * t / LOOP_SECONDS + 1.3)
    )
    sizzle_hi = bandpass(rng.standard_normal(n), 2400.0, 7200.0, order=2) * 0.065 * sizzle_mod
    simmer_mid = bandpass(pink_noise(rng, n), 380.0, 1400.0, order=2) * 0.085 * sizzle_mod
    out[:, 0] += (sizzle_hi + simmer_mid) * 0.85
    out[:, 1] += (sizzle_hi + simmer_mid) * 0.45

    # Soft stockpot bubbles popping intermittently
    n_bubbles = 42
    for _ in range(n_bubbles):
        pos = int(rng.uniform(0.3, LOOP_SECONDS - 0.3) * SR)
        dur = int(rng.uniform(0.035, 0.075) * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f0 = rng.uniform(210.0, 420.0)
        f1 = f0 * rng.uniform(1.45, 2.05)
        freq = np.linspace(f0, f1, dur)
        ph = 2 * math.pi * np.cumsum(freq) / SR
        env = np.sin(math.pi * np.linspace(0.0, 1.0, dur)) ** 1.2 * np.exp(-k * 18.0)
        bub = np.sin(ph) * env * rng.uniform(0.04, 0.085)
        out[pos : pos + dur, 0] += bub * 0.82
        out[pos : pos + dur, 1] += bub * 0.42

    return out


def _add_pot_and_saucer_clatter(buf: np.ndarray, rng: np.random.Generator) -> None:
    """Gentle metallic pot lid settle (left) and ceramic saucer clinks on the dish rack (right)."""
    n = len(buf)

    # Soft pot lid / saucepan settle
    for t0 in (5.2, 17.8, 27.4):
        pos = int(t0 * SR)
        dur = int(0.42 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f0 = rng.uniform(520.0, 740.0)
        clank = (
            0.55 * np.sin(2 * math.pi * f0 * k) * np.exp(-k * 14.0)
            + 0.30 * np.sin(2 * math.pi * (f0 * 1.63) * k) * np.exp(-k * 20.0)
            + 0.20 * np.sin(2 * math.pi * (f0 * 2.41) * k) * np.exp(-k * 28.0)
        )
        # Small wobble settle bounce
        off = int(0.09 * SR)
        clank[off:] += 0.45 * clank[: dur - off]
        amp = rng.uniform(0.045, 0.075)
        buf[pos : pos + dur, 0] += clank * amp * 0.82
        buf[pos : pos + dur, 1] += clank * amp * 0.48

    # Ceramic saucer / plate clink near dish rack (right)
    for t0 in (10.4, 22.6):
        pos = int(t0 * SR)
        dur = int(0.28 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f0 = rng.uniform(1950.0, 2650.0)
        clink = (
            0.60 * np.sin(2 * math.pi * f0 * k) * np.exp(-k * 26.0)
            + 0.30 * np.sin(2 * math.pi * (f0 * 1.54) * k) * np.exp(-k * 38.0)
        )
        amp = rng.uniform(0.04, 0.065)
        buf[pos : pos + dur, 0] += clink * amp * 0.35
        buf[pos : pos + dur, 1] += clink * amp * 0.85


def _add_sink_drips(buf: np.ndarray, rng: np.random.Generator) -> None:
    """Occasional soft water drops into the big kitchen sink (right)."""
    n = len(buf)
    for t0 in (3.1, 8.7, 14.2, 20.5, 25.9, 30.2):
        pos = int(t0 * SR)
        dur = int(0.08 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f0 = rng.uniform(980.0, 1280.0)
        freq = f0 * (1.0 + 0.65 * (1.0 - np.exp(-k * 45.0)))
        ph = 2 * math.pi * np.cumsum(freq) / SR
        drip = np.sin(ph) * np.exp(-k * 42.0) * rng.uniform(0.04, 0.065)
        buf[pos : pos + dur, 0] += drip * 0.35
        buf[pos : pos + dur, 1] += drip * 0.85


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4574)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 2 * SR

    buf = _synth_kitchen_bed(rng, n_ext)
    _add_pot_and_saucer_clatter(buf, rng)
    _add_sink_drips(buf, rng)

    amb = stereo_echo(buf, delay_l_s=0.055, delay_r_s=0.082, feedback=0.18, wet=0.18, damp_hz=2800.0)
    looped = make_seamless_loop(amb, n, xfade_s=0.25)
    looped = highpass(lowpass(looped, 6800.0, order=2), 32.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/kitchen — Cozy Pub Kitchen Sizzle & Clatter",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/kitchen (cozy pub kitchen sizzle, pot clatter, room tone).",
        "frontend/public/sounds/ambience/kitchen.ogg",
    )
    print(f"kitchen: {build(args.out, args.preview)}")
