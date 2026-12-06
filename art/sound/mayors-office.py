#!/usr/bin/env python3
"""ambience/mayors-office — Quiet wood-panelled civic office tone with a steady, dignified
mahogany grandfather clock tick-tock and faint distant city hush (~32 s seamless loop).

    python3 art/sound/mayors-office.py \
        --out frontend/public/sounds/ambience/mayors-office.ogg \
        [--preview docs/screenshots/sound/mayors-office]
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

LOOP_SECONDS = 32.0  # Exact 32 ticks = 16 tick-tock pairs at 1.0 s intervals


def _synth_civic_room(rng: np.random.Generator, n: int) -> np.ndarray:
    """Quiet grand wood-panelled office air & faint muted city dusk outside tall windows."""
    t = np.arange(n, dtype=np.float64) / SR
    drift = 0.88 + 0.12 * np.sin(2 * math.pi * 2.0 * t / LOOP_SECONDS)
    low_l = lowpass(pink_noise(rng, n), 170.0, order=2) * 0.14 * drift
    low_r = lowpass(pink_noise(rng, n), 170.0, order=2) * 0.14 * drift
    air_l = bandpass(pink_noise(rng, n), 280.0, 1500.0, order=2) * 0.032
    air_r = bandpass(pink_noise(rng, n), 280.0, 1500.0, order=2) * 0.032

    out = np.zeros((n, 2), dtype=np.float64)
    out[:, 0] = low_l + air_l
    out[:, 1] = low_r + air_r
    return out


def _add_grandfather_clock(buf: np.ndarray, rng: np.random.Generator) -> None:
    """Warm mahogany grandfather clock alternating tick (higher) & tock (lower) every 1.0 s."""
    n = len(buf)
    pan = 0.72  # clock standing toward the right wall
    g_l = math.cos(pan * math.pi * 0.5)
    g_r = math.sin(pan * math.pi * 0.5)

    for sec in range(int(LOOP_SECONDS)):
        is_tick = (sec % 2) == 0
        pos = int((sec + 0.18) * SR)
        dur = int(0.085 * SR)
        if pos + dur >= n:
            break
        k = np.arange(dur, dtype=np.float64) / SR
        # Escapement click + hollow mahogany cabinet resonance
        f_wood = 1120.0 if is_tick else 890.0
        f_body = 310.0 if is_tick else 255.0
        click = bandpass(rng.standard_normal(dur), 1600.0, 4200.0, order=2) * np.exp(-k * 160.0) * 0.45
        wood = np.sin(2 * math.pi * f_wood * k) * np.exp(-k * 95.0) * 0.42
        body = np.sin(2 * math.pi * f_body * k) * np.exp(-k * 58.0) * 0.50
        # Subtle brass pendulum escapement micro-bounce 14 ms later
        bounce = np.zeros(dur, dtype=np.float64)
        off = int(0.014 * SR)
        bounce[off:] = np.sin(2 * math.pi * (f_wood * 1.18) * k[: dur - off]) * np.exp(-k[: dur - off] * 140.0) * 0.14

        sig = (click + wood + body + bounce) * (0.095 if is_tick else 0.085)
        buf[pos : pos + dur, 0] += sig * g_l
        buf[pos : pos + dur, 1] += sig * g_r


def _add_paper_rustle(buf: np.ndarray, rng: np.random.Generator, start_s: float) -> None:
    """Brief quiet civic parchment / desk-paper rustle mid-loop."""
    n = len(buf)
    pos = int(start_s * SR)
    dur = int(0.45 * SR)
    if pos + dur >= n:
        return
    env = np.sin(math.pi * np.linspace(0.0, 1.0, dur)) ** 1.6
    rustle = bandpass(rng.standard_normal(dur), 1400.0, 4800.0, order=2) * env * 0.022
    buf[pos : pos + dur, 0] += rustle * 0.72
    buf[pos : pos + dur, 1] += rustle * 0.52


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4576)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 2 * SR

    buf = _synth_civic_room(rng, n_ext)
    _add_grandfather_clock(buf, rng)
    _add_paper_rustle(buf, rng, start_s=13.5)

    amb = stereo_echo(buf, delay_l_s=0.075, delay_r_s=0.115, feedback=0.20, wet=0.22, damp_hz=2200.0)
    looped = make_seamless_loop(amb, n, xfade_s=0.20)
    looped = highpass(lowpass(looped, 5200.0, order=2), 32.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/mayors-office — Quiet Civic Office & Grandfather Clock",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/mayors-office (quiet civic office & soft grandfather clock tick).",
        "frontend/public/sounds/ambience/mayors-office.ogg",
    )
    print(f"mayors-office: {build(args.out, args.preview)}")
