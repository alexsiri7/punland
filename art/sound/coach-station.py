#!/usr/bin/env python3
"""ambience/coach-station — Dusk coach station ambience: warm low diesel engines idling,
distant echoing tannoy chime, passing pavement footsteps, and soft cooing pigeons (~36 s
seamless loop).

    python3 art/sound/coach-station.py \
        --out frontend/public/sounds/ambience/coach-station.ogg \
        [--preview docs/screenshots/sound/coach-station]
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

LOOP_SECONDS = 36.0


def _synth_idle_engines(rng: np.random.Generator, n: int) -> np.ndarray:
    """Two distant idling diesel coach engines with gentle chug modulation & concrete air."""
    t = np.arange(n, dtype=np.float64) / SR
    # Integer harmonic frequencies for seamless loop continuity
    chug1 = 1.0 + 0.18 * np.sin(2 * math.pi * (round(11.5 * LOOP_SECONDS) / LOOP_SECONDS) * t)
    chug2 = 1.0 + 0.14 * np.sin(2 * math.pi * (round(13.2 * LOOP_SECONDS) / LOOP_SECONDS) * t + 1.1)

    eng1 = (
        0.55 * np.sin(2 * math.pi * 42.0 * t)
        + 0.35 * np.sin(2 * math.pi * 84.0 * t + 0.4)
        + 0.18 * np.sin(2 * math.pi * 126.0 * t + 0.8)
    ) * chug1
    eng2 = (
        0.45 * np.sin(2 * math.pi * 48.0 * t + 0.9)
        + 0.25 * np.sin(2 * math.pi * 96.0 * t + 1.4)
    ) * chug2

    rumble_l = lowpass(pink_noise(rng, n), 180.0, order=2) * 0.26
    rumble_r = lowpass(pink_noise(rng, n), 180.0, order=2) * 0.26
    air_l = bandpass(pink_noise(rng, n), 350.0, 2200.0, order=2) * 0.045
    air_r = bandpass(pink_noise(rng, n), 350.0, 2200.0, order=2) * 0.045

    out = np.zeros((n, 2), dtype=np.float64)
    out[:, 0] = eng1 * 0.14 + eng2 * 0.07 + rumble_l + air_l
    out[:, 1] = eng1 * 0.08 + eng2 * 0.13 + rumble_r + air_r
    return out


def _add_tannoy_chime(buf: np.ndarray, start_s: float) -> None:
    """Distant echoing 3-note station tannoy bell chime (G5 -> E5 -> C5) + muffled PA tail."""
    notes = [(0.0, 783.99), (0.42, 659.25), (0.84, 523.25)]
    n = len(buf)
    chime_buf = np.zeros((int(4.5 * SR), 2), dtype=np.float64)
    for off_s, freq in notes:
        p0 = int(off_s * SR)
        dur = int(1.6 * SR)
        k = np.arange(dur, dtype=np.float64) / SR
        # Warm electric PA chime bell (fundamental + 2nd + soft 3rd harmonic)
        tone = (
            0.70 * np.sin(2 * math.pi * freq * k) * np.exp(-k * 2.8)
            + 0.22 * np.sin(2 * math.pi * (freq * 2.0) * k) * np.exp(-k * 4.5)
            + 0.08 * np.sin(2 * math.pi * (freq * 3.0) * k) * np.exp(-k * 7.0)
        )
        # Soft attack
        att = min(int(0.012 * SR), dur)
        tone[:att] *= np.linspace(0.0, 1.0, att)
        chime_buf[p0 : p0 + dur, 0] += tone * 0.085
        chime_buf[p0 : p0 + dur, 1] += tone * 0.065

    # Telephone/PA horn bandpass + cavernous coach-bay echo!
    chime_pa = bandpass(chime_buf, 420.0, 2800.0, order=2)
    chime_pa = stereo_echo(chime_pa, delay_l_s=0.22, delay_r_s=0.31, feedback=0.45, wet=0.55, damp_hz=1800.0)
    pos = int(start_s * SR)
    m = min(len(chime_pa), n - pos)
    if m > 0:
        buf[pos : pos + m] += chime_pa[:m]


def _add_footsteps(buf: np.ndarray, rng: np.random.Generator, start_s: float, count: int, pan_start: float, pan_end: float) -> None:
    """Gentle passing pavement footsteps walking across the coach platform."""
    n = len(buf)
    t = start_s
    for i in range(count):
        pos = int(t * SR)
        dur = int(0.095 * SR)
        if pos + dur >= n:
            break
        k = np.arange(dur, dtype=np.float64) / SR
        # Heel thud + soft concrete scuff
        thud = np.sin(2 * math.pi * rng.uniform(95.0, 130.0) * k) * np.exp(-k * 48.0) * 0.45
        scuff = bandpass(rng.standard_normal(dur), 900.0, 3600.0, order=2) * np.exp(-k * 42.0) * 0.35
        step = (thud + scuff) * rng.uniform(0.05, 0.08)
        frac = i / max(1, count - 1)
        pan = pan_start + (pan_end - pan_start) * frac
        buf[pos : pos + dur, 0] += step * math.cos(pan * math.pi * 0.5)
        buf[pos : pos + dur, 1] += step * math.sin(pan * math.pi * 0.5)
        t += rng.uniform(0.50, 0.58)


def _add_pigeon_coo(buf: np.ndarray, rng: np.random.Generator, start_s: float, pan: float) -> None:
    """Soft cooing station pigeons perched in the rafters (classic 'coo-roo-c'too-coo' warble)."""
    n = len(buf)
    syllables = [(0.0, 0.32, 460.0, 510.0), (0.38, 0.24, 495.0, 445.0), (0.68, 0.42, 470.0, 420.0)]
    for off_s, dur_s, f0, f1 in syllables:
        pos = int((start_s + off_s) * SR)
        dur = int(dur_s * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        # Gentle pitch glide + soft throat trill (~26 Hz vibrato)
        freq = np.linspace(f0, f1, dur) + 14.0 * np.sin(2 * math.pi * 26.0 * k)
        phase = 2 * math.pi * np.cumsum(freq) / SR
        env = np.sin(math.pi * np.linspace(0.0, 1.0, dur)) ** 1.4
        coo = (0.8 * np.sin(phase) + 0.2 * np.sin(2.0 * phase)) * env * rng.uniform(0.025, 0.042)
        buf[pos : pos + dur, 0] += coo * math.cos(pan * math.pi * 0.5)
        buf[pos : pos + dur, 1] += coo * math.sin(pan * math.pi * 0.5)


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4094)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 3 * SR

    buf = _synth_idle_engines(rng, n_ext)
    # Distant station tannoy chime once per loop
    _add_tannoy_chime(buf, start_s=12.5)
    # Two quiet passers-by walking across the concrete bays
    _add_footsteps(buf, rng, start_s=3.0, count=9, pan_start=0.15, pan_end=0.82)
    _add_footsteps(buf, rng, start_s=23.5, count=7, pan_start=0.85, pan_end=0.25)
    # Cooing pigeons perched in the rafters
    _add_pigeon_coo(buf, rng, start_s=7.2, pan=0.72)
    _add_pigeon_coo(buf, rng, start_s=19.8, pan=0.28)
    _add_pigeon_coo(buf, rng, start_s=30.4, pan=0.62)

    looped = make_seamless_loop(buf, n, xfade_s=0.25)
    looped = highpass(lowpass(looped, 6200.0, order=2), 30.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/coach-station — Idling Engines, Tannoy Chime, Footsteps & Pigeons",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/coach-station (engines, tannoy chime, footsteps, pigeons).",
        "frontend/public/sounds/ambience/coach-station.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"coach-station: {metrics}")
