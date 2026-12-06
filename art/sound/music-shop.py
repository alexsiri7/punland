#!/usr/bin/env python3
"""ambience/music-shop — Quiet wood-panelled music shop room tone with faint street air
and occasional soft distant acoustic guitar harmonics & open-string swells (~36 s seamless
loop).

    python3 art/sound/music-shop.py \
        --out frontend/public/sounds/ambience/music-shop.ogg \
        [--preview docs/screenshots/sound/music-shop]
"""

from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mido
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
    stereo_echo,
)
from lib.melody import TICKS_PER_BEAT, add_note, write_events

LOOP_SECONDS = 36.0


def _synth_shop_room_tone(rng: np.random.Generator, n: int) -> np.ndarray:
    """Warm quiet wooden shop air + very faint muffled High Street rumble outside."""
    t = np.arange(n, dtype=np.float64) / SR
    drift = 0.85 + 0.15 * np.sin(2 * math.pi * 3.0 * t / LOOP_SECONDS)
    low_l = lowpass(pink_noise(rng, n), 210.0, order=2) * 0.12 * drift
    low_r = lowpass(pink_noise(rng, n), 210.0, order=2) * 0.12 * drift
    air_l = bandpass(pink_noise(rng, n), 300.0, 1900.0, order=2) * 0.035
    air_r = bandpass(pink_noise(rng, n), 300.0, 1900.0, order=2) * 0.035

    out = np.zeros((n, 2), dtype=np.float64)
    out[:, 0] = low_l + air_l
    out[:, 1] = low_r + air_r
    return out


def _render_distant_guitar_harmonics() -> np.ndarray:
    """Sparse, soft distant acoustic guitar open-string harmonics & gentle resonance."""
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(60), time=0))  # 1 beat = 1 s
    ev: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=24, time=0)),  # Nylon Guitar
        (0, mido.Message("control_change", channel=0, control=7, value=72, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=78, time=0)),
    ]

    # Delicate sparse harmonic chimes & gentle back-room tuning swells (non-melodic ambience)
    events = [
        # Soft open E-B-G natural 12th-fret harmonic shimmer
        (3.0, 64, 2.8, 48),
        (3.6, 71, 2.6, 44),
        (4.3, 76, 3.0, 42),
        # Gentle resonant D-A open strings tested softly
        (13.2, 62, 2.6, 46),
        (13.9, 69, 2.8, 44),
        (14.7, 74, 3.0, 40),
        # Warm soft G-B-D harmonic ring
        (23.5, 67, 2.6, 46),
        (24.2, 71, 2.6, 42),
        (25.0, 79, 3.2, 44),
        # Final distant soft A-E fifth shimmer
        (31.4, 69, 2.8, 44),
        (32.1, 76, 3.0, 40),
    ]
    for t_s, pitch, dur_s, vel in events:
        add_note(ev, 0, pitch, t_s, dur_s, vel)

    ev.append((int((LOOP_SECONDS + 3.0) * TICKS_PER_BEAT), mido.Message("control_change", channel=0, control=123, value=0)))
    write_events(tr, ev)
    mid.tracks.append(tr)
    return render_midi(mid, gain=0.65, reverb=True, reverb_room=0.65, reverb_damp=0.45, reverb_level=0.55)


def _add_wood_creaks(buf: np.ndarray, rng: np.random.Generator) -> None:
    """Subtle cosy old wooden floorboard settle inside the shop."""
    n = len(buf)
    for t0, pan in ((9.4, 0.32), (28.2, 0.68)):
        pos = int(t0 * SR)
        dur = int(0.18 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f = np.linspace(195.0, 245.0, dur) + 14.0 * np.sin(2 * math.pi * 18.0 * k)
        ph = 2 * math.pi * np.cumsum(f) / SR
        env = np.sin(math.pi * np.linspace(0.0, 1.0, dur)) ** 1.8
        creak = bandpass(0.7 * np.sin(ph) + 0.3 * np.sin(2 * ph), 160.0, 900.0, order=2) * env * 0.025
        buf[pos : pos + dur, 0] += creak * math.cos(pan * math.pi * 0.5)
        buf[pos : pos + dur, 1] += creak * math.sin(pan * math.pi * 0.5)


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4575)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 3 * SR

    room = _synth_shop_room_tone(rng, n_ext)
    _add_wood_creaks(room, rng)

    guitar = _render_distant_guitar_harmonics()
    m = min(len(guitar), n_ext)
    # Softly veiled distant guitar harmonics sitting warmly in the shop air
    room[:m] += lowpass(guitar[:m], 3200.0, order=2) * 0.32

    amb = stereo_echo(room, delay_l_s=0.11, delay_r_s=0.17, feedback=0.25, wet=0.24, damp_hz=2400.0)
    looped = make_seamless_loop(amb, n, xfade_s=0.25)
    looped = highpass(lowpass(looped, 5600.0, order=2), 34.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/music-shop — Quiet Shop Room Tone & Distant Guitar Harmonics",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/music-shop (quiet shop room tone & soft distant guitar harmonics).",
        "frontend/public/sounds/ambience/music-shop.ogg",
    )
    print(f"music-shop: {build(args.out, args.preview)}")
