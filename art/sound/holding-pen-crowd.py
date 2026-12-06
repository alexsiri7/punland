#!/usr/bin/env python3
"""ambience/holding-pen-crowd — The Holding Pen basement before a show: warm low-mid crowd
murmur, intermittent clinking pint glasses, and a bass guitar plucking open strings to tune
(no melody, ~36 s seamless loop).

    python3 art/sound/holding-pen-crowd.py \
        --out frontend/public/sounds/ambience/holding-pen-crowd.ogg \
        [--preview docs/screenshots/sound/holding-pen-crowd]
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


def _synth_crowd_murmur(rng: np.random.Generator, n: int) -> np.ndarray:
    """Multi-band formant-modulated basement pub-crowd babble (no melody, warm stereo)."""
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros((n, 2), dtype=np.float64)

    # Warm basement room rumble bed
    room_l = lowpass(pink_noise(rng, n), 240.0, order=2) * 0.20
    room_r = lowpass(pink_noise(rng, n), 240.0, order=2) * 0.20
    out[:, 0] += room_l
    out[:, 1] += room_r

    # 8 overlapping conversational "voice groups" panned across the basement room
    formants = [
        (260.0, 580.0),
        (320.0, 740.0),
        (400.0, 920.0),
        (520.0, 1250.0),
        (290.0, 660.0),
        (460.0, 1100.0),
        (360.0, 840.0),
        (600.0, 1500.0),
    ]
    for idx, (f_lo, f_hi) in enumerate(formants):
        src = bandpass(pink_noise(rng, n), f_lo, f_hi, order=2)
        # Periodic syllabic & conversational envelope (integer cycles over LOOP_SECONDS!)
        c1 = rng.integers(5, 13)
        c2 = rng.integers(17, 37)
        c3 = rng.integers(45, 95)
        p1, p2, p3 = rng.uniform(0, 2 * math.pi, size=3)
        env = (
            0.48
            + 0.22 * np.sin(2 * math.pi * c1 * t / LOOP_SECONDS + p1)
            + 0.18 * np.sin(2 * math.pi * c2 * t / LOOP_SECONDS + p2)
            + 0.12 * np.sin(2 * math.pi * c3 * t / LOOP_SECONDS + p3)
        )
        env = np.clip(env, 0.08, 1.0)
        pan = 0.18 + 0.64 * (idx / (len(formants) - 1))
        sig = src * env * 0.14
        out[:, 0] += sig * math.cos(pan * math.pi * 0.5)
        out[:, 1] += sig * math.sin(pan * math.pi * 0.5)
    return out


def _add_glass_clinks(buf: np.ndarray, rng: np.random.Generator) -> None:
    """Subtle intermittent clinking pint glasses at the basement bar."""
    n = len(buf)
    times = [2.6, 7.8, 13.4, 18.9, 24.5, 29.8, 33.6]
    for t0 in times:
        pos = int(t0 * SR)
        dur = int(0.35 * SR)
        if pos + dur >= n:
            continue
        k = np.arange(dur, dtype=np.float64) / SR
        f0 = rng.uniform(2450.0, 3450.0)
        # Inharmonic glass partials with crisp fast ring-down
        clink = (
            0.55 * np.sin(2 * math.pi * f0 * k) * np.exp(-k * 22.0)
            + 0.30 * np.sin(2 * math.pi * (f0 * 1.48) * k) * np.exp(-k * 31.0)
            + 0.15 * np.sin(2 * math.pi * (f0 * 2.13) * k) * np.exp(-k * 42.0)
        )
        # Optional double-tap clink
        if rng.random() < 0.55:
            off = int(rng.uniform(0.05, 0.11) * SR)
            if off < dur:
                clink[off:] += 0.6 * clink[: dur - off]
        amp = rng.uniform(0.035, 0.065)
        pan = rng.uniform(0.25, 0.85)
        buf[pos : pos + dur, 0] += clink * amp * math.cos(pan * math.pi * 0.5)
        buf[pos : pos + dur, 1] += clink * amp * math.sin(pan * math.pi * 0.5)


def _render_bass_tuning() -> np.ndarray:
    """Sparse open-string bass tuning plucks (E1, A1, D2, G2) with slight pitch-bend settling."""
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(60), time=0))  # 1 beat = 1 s
    ev: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=33, time=0)),  # Electric Bass (finger)
        (0, mido.Message("control_change", channel=0, control=7, value=82, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=40, time=0)),
    ]
    # Sparse isolated tuning plucks — clearly tuning, not a melody!
    plucks = [
        (4.2, 28, -900, 0),    # low E slightly flat -> tuned up
        (6.4, 28, -250, 0),    # low E closer
        (8.1, 28, 0, 0),       # low E in tune
        (15.5, 33, 650, 0),    # A string slightly sharp -> tuned down
        (17.7, 33, 0, 0),      # A string in tune
        (25.8, 38, -500, 0),   # D string flat -> up
        (27.9, 38, 0, 0),      # D string in tune
        (31.5, 43, 0, 0),      # G string check
    ]
    for t_s, pitch, bend_start, bend_end in plucks:
        t0 = int(t_s * TICKS_PER_BEAT)
        ev.append((t0, mido.Message("pitchwheel", channel=0, pitch=bend_start)))
        add_note(ev, 0, pitch, t_s, 1.55, 76)
        if bend_start != bend_end:
            for step in range(1, 9):
                ts = int((t_s + 0.15 + step * 0.12) * TICKS_PER_BEAT)
                val = int(bend_start + (bend_end - bend_start) * (step / 8.0))
                ev.append((ts, mido.Message("pitchwheel", channel=0, pitch=val)))
    ev.append((int((LOOP_SECONDS + 2.5) * TICKS_PER_BEAT), mido.Message("control_change", channel=0, control=123, value=0)))
    write_events(tr, ev)
    mid.tracks.append(tr)
    return render_midi(mid, gain=0.65, reverb=True, reverb_room=0.55, reverb_damp=0.45, reverb_level=0.45)


def build(out_path: str, preview_dir: str | None) -> dict:
    rng = np.random.default_rng(4093)
    n = int(round(LOOP_SECONDS * SR))
    n_ext = n + 2 * SR

    crowd = _synth_crowd_murmur(rng, n_ext)
    _add_glass_clinks(crowd, rng)
    bass = _render_bass_tuning()
    m = min(len(bass), n_ext)
    crowd[:m] += lowpass(bass[:m], 1400.0, order=2) * 0.55

    # Basement slapback ambience
    amb = stereo_echo(crowd, delay_l_s=0.09, delay_r_s=0.14, feedback=0.22, wet=0.22, damp_hz=2400.0)
    looped = make_seamless_loop(amb, n, xfade_s=0.25)
    looped = highpass(lowpass(looped, 6500.0, order=2), 35.0, order=2)
    return export_sound(
        looped,
        out_path,
        kind="ambience",
        loop=True,
        title="ambience/holding-pen-crowd — Basement Crowd, Glasses & Bass Tuning",
        preview_dir=preview_dir,
        vorbis_quality=3.5,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render ambience/holding-pen-crowd (basement crowd, glasses, bass tuning).",
        "frontend/public/sounds/ambience/holding-pen-crowd.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"holding-pen-crowd: {metrics}")
