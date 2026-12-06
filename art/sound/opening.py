#!/usr/bin/env python3
"""ambience/opening — Cool dusk street breeze outside The Three Crows with gentle evening
city air and warm, heavily muffled pub music & bar chatter drifting out from behind the
heavy wooden door (~36 s seamless loop).

    python3 art/sound/opening.py \
        --out frontend/public/sounds/ambience/opening.ogg \
        [--preview docs/screenshots/sound/opening]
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
    render_midi,
)
from lib.melody import build_pub_midi

LOOP_SECONDS = 36.0


def _synth_dusk_breeze(rng: np.random.Generator, n: int) -> np.ndarray:
    """Cool dusk street air & soft periodic evening wind gusts along the pavement."""
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float64)

    # Slow natural wind swells (integer cycles over LOOP_SECONDS)
    gust_l = (
        0.55
        + 0.28 * np.sin(2 * math.pi * 2.0 * t / LOOP_SECONDS + 0.3)
        + 0.17 * np.sin(2 * math.pi * 5.0 * t / LOOP_SECONDS + 1.9)
    )
    gust_r = (
        0.55
        + 0.28 * np.sin(2 * math.pi * 2.0 * t / LOOP_SECONDS + 0.9)
        + 0.17 * np.sin(2 * math.pi * 5.0 * t / LOOP_SECONDS + 2.4)
    )

    wind_l = bandpass(pink_noise(rng, n), 180.0, 920.0, order=2) * 0.16 * gust_l
    wind_r = bandpass(pink_noise(rng, n), 180.0, 920.0, order=2) * 0.16 * gust_r
    air_l = bandpass(pink_noise(rng, n), 800.0, 2600.0, order=2) * 0.042 * gust_l
    air_r = bandpass(pink_noise(rng, n), 800.0, 2600.0, order=2) * 0.042 * gust_r

    # Distant muted city dusk bed
    city_l = lowpass(pink_noise(rng, n), 150.0, order=2) * 0.15
    city_r = lowpass(pink_noise(rng, n), 150.0, order=2) * 0.15

    out[:, 0] = wind_l + air_l + city_l
    out[:, 1] = wind_r + air_r + city_r
    return out


def _synth_muffled_pub_warmth(rng: np.random.Generator, n: int) -> np.ndarray:
    """Warm, heavily low-passed leak of The Three Crows jukebox & muffled bar chatter."""
    # Render 14 bars of the pub jukebox (14 * 4 * 60 / 96 = 35.0 s), wrap smoothly
    mid, pub_s = build_pub_midi(bars=14, seed=4091)
    raw = render_midi(mid, gain=0.68, reverb=True, reverb_room=0.50, reverb_damp=0.70, reverb_level=0.45)
    pub_loop = make_seamless_loop(raw, int(round(pub_s * SR)), xfade_s=0.15)

    # Tile & crossfade to n samples, then filter heavily as though heard through a thick oak door
    reps = (n // len(pub_loop)) + 2
    tiled = np.tile(pub_loop, (reps, 1))[:n]
    muffled_music = lowpass(highpass(tiled, 55.0, order=2), 340.0, order=3) * 0.36

    # Soft muffled bar murmur behind the door
    t = np.arange(n, dtype=np.float64) / SR
    murmur_env = 0.65 + 0.25 * np.sin(2 * math.pi * 6.0 * t / LOOP_SECONDS + 0.7)
    murmur = bandpass(pink_noise(rng, n), 160.0, 480.0, order=2) * 0.095 * murmur_env

    out = np.zeros((n, 2), dtype=np.float64)
    # Pub door is slightly left-of-centre on the street facade
    out[:, 0] = muffled_music[:, 0] * 0.90 + murmur * 0.85
    out[:, 1] = muffled_music[:, 1] * 0.62 + murmur * 0.58
    return out


def _add_distant_crow_caw(buf: np.ndarray, rng: np.random.Generator, start_s: float, pan: float) -> None:
    """One very soft, far-off evening crow call perched on the pub eaves."""
    n = len(buf)
    for off_s in (0.0, 0.42):
        pos = int((start_s + off_s) * SR)
        dur = int(0.24 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f = np.linspace(640.0, 520.0, dur) + 18.0 * np.sin(2 * math.pi * 42.0 * k)
        ph = 2 * math.pi * np.cumsum(f) / SR
        env = np.sin(math.pi * np.linspace(0.0, 1.0, dur)) ** 1.3
        caw = bandpass(0.5 * np.sin(ph) + 0.35 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph), 450.0, 1900.0, order=2)
        caw = caw * env * rng.uniform(0.018, 0.026)
        buf[pos : pos + dur, 0] += caw * math.cos(pan * math.pi * 0.5)
        buf[pos : pos + dur, 1] += caw * math.sin(pan * math.pi * 0.5)


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4577)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 2 * SR

    breeze = _synth_dusk_breeze(rng, n_ext)
    pub_leak = _synth_muffled_pub_warmth(rng, n_ext)
    mixed = breeze + pub_leak
    _add_distant_crow_caw(mixed, rng, start_s=21.5, pan=0.76)

    looped = make_seamless_loop(mixed, n, xfade_s=0.30)
    looped = highpass(lowpass(looped, 4800.0, order=2), 30.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/opening — Cool Dusk Breeze & Muffled Pub Warmth",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/opening (cool dusk street breeze & distant muffled pub warmth).",
        "frontend/public/sounds/ambience/opening.ogg",
    )
    print(f"opening: {build(args.out, args.preview)}")
