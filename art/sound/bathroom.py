#!/usr/bin/env python3
"""ambience/bathroom — Tiled basement bathroom next to The Holding Pen: subtle fluorescent
light & extractor hum, occasional tiled sink drips, and muffled bass thump pulsing through
the wall from the live-music room next door (~32 s seamless loop at 120 BPM).

    python3 art/sound/bathroom.py \
        --out frontend/public/sounds/ambience/bathroom.ogg \
        [--preview docs/screenshots/sound/bathroom]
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

LOOP_SECONDS = 32.0  # 64 beats at 120 BPM -> exact seamless thump loop


def _synth_tiled_hum(rng: np.random.Generator, n: int) -> np.ndarray:
    """Subtle tiled-room fluorescent tube buzz & basement ventilation air."""
    t = np.arange(n, dtype=np.float64) / SR
    f1 = round(100.0 * LOOP_SECONDS) / LOOP_SECONDS
    f2 = round(200.0 * LOOP_SECONDS) / LOOP_SECONDS
    f3 = round(300.0 * LOOP_SECONDS) / LOOP_SECONDS
    buzz = (
        0.55 * np.sin(2 * math.pi * f1 * t)
        + 0.28 * np.sin(2 * math.pi * f2 * t + 0.5)
        + 0.12 * np.sin(2 * math.pi * f3 * t + 1.2)
    ) * 0.055

    air_l = bandpass(pink_noise(rng, n), 240.0, 2200.0, order=2) * 0.045
    air_r = bandpass(pink_noise(rng, n), 240.0, 2200.0, order=2) * 0.045
    out = np.zeros((n, 2), dtype=np.float64)
    out[:, 0] = buzz + air_l
    out[:, 1] = buzz * 0.94 + air_r
    return out


def _synth_muffled_wall_bass(n: int) -> np.ndarray:
    """Muffled live-venue kick & bass thump bleeding through the left wall from The Holding Pen."""
    out = np.zeros((n, 2), dtype=np.float64)
    beat_s = 0.5  # 120 BPM
    total_beats = int(LOOP_SECONDS / beat_s)

    # Simple muffled 4-bar pub-rock bass root pattern (A1, A1, F1, G1)
    bass_notes = [55.0, 55.0, 55.0, 55.0, 55.0, 55.0, 55.0, 55.0, 43.65, 43.65, 43.65, 43.65, 49.0, 49.0, 49.0, 49.0]

    for b in range(total_beats):
        pos = int(b * beat_s * SR)
        # Kick thump on beats 1 & 3, softer off-beat pulse on 2 & 4
        dur_k = int(0.28 * SR)
        if pos + dur_k < n:
            k = np.arange(dur_k, dtype=np.float64) / SR
            f_kick = 46.0 + 48.0 * np.exp(-k * 26.0)
            ph = 2 * math.pi * np.cumsum(f_kick) / SR
            amp = 0.26 if (b % 2 == 0) else 0.13
            kick = np.sin(ph) * np.exp(-k * 11.5) * amp
            out[pos : pos + dur_k, 0] += kick * 0.92
            out[pos : pos + dur_k, 1] += kick * 0.68

        # Warm muffled bass guitar note every beat
        dur_b = int(0.42 * SR)
        if pos + dur_b < n:
            k = np.arange(dur_b, dtype=np.float64) / SR
            fb = bass_notes[b % len(bass_notes)]
            note = (0.75 * np.sin(2 * math.pi * fb * k) + 0.25 * np.sin(2 * math.pi * (fb * 2.0) * k))
            env = (1.0 - np.exp(-k * 45.0)) * np.exp(-k * 5.2)
            sig = note * env * (0.14 if (b % 2 == 0) else 0.10)
            out[pos : pos + dur_b, 0] += sig * 0.88
            out[pos : pos + dur_b, 1] += sig * 0.62

    # Heavy wall low-pass filter so it genuinely sounds muffled through masonry!
    return lowpass(highpass(out, 32.0, order=2), 185.0, order=3)


def _add_tiled_drips(buf: np.ndarray, rng: np.random.Generator) -> None:
    """Crisp occasional water drips into the porcelain sink with bright tiled room echo."""
    n = len(buf)
    drip_buf = np.zeros_like(buf)
    for t0 in (2.3, 6.8, 11.4, 15.9, 20.6, 25.1, 29.7):
        pos = int(t0 * SR)
        dur = int(0.065 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f0 = rng.uniform(1180.0, 1520.0)
        freq = f0 * (1.0 + 0.72 * (1.0 - np.exp(-k * 55.0)))
        ph = 2 * math.pi * np.cumsum(freq) / SR
        drip = np.sin(ph) * np.exp(-k * 48.0) * rng.uniform(0.055, 0.085)
        drip_buf[pos : pos + dur, 0] += drip * 0.45
        drip_buf[pos : pos + dur, 1] += drip * 0.85

    # Small bright tiled bathroom slapback
    wet = stereo_echo(drip_buf, delay_l_s=0.032, delay_r_s=0.047, feedback=0.35, wet=0.45, damp_hz=4200.0)
    buf += wet


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4578)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 2 * SR

    hum = _synth_tiled_hum(rng, n_ext)
    bass = _synth_muffled_wall_bass(n_ext)
    mixed = hum + bass
    _add_tiled_drips(mixed, rng)

    looped = make_seamless_loop(mixed, n, xfade_s=0.18)
    looped = highpass(lowpass(looped, 5400.0, order=2), 30.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/bathroom — Tiled Room Hum & Muffled Venue Bass",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/bathroom (tiled room hum & muffled bass thump from next door).",
        "frontend/public/sounds/ambience/bathroom.ogg",
    )
    print(f"bathroom: {build(args.out, args.preview)}")
