#!/usr/bin/env python3
"""music/online-world — Subtle, cool indie lo-fi synth bed with gentle screen-hum pulse,
warm Rhodes electric piano chords, and delicate arpeggiated sparkles for Online World rooms
(~34.3 s seamless loop at 84 BPM).

    python3 art/sound/online-world.py \
        --out frontend/public/sounds/music/online-world.ogg \
        [--preview docs/screenshots/sound/online-world]
"""

from __future__ import annotations

import math
import os
import random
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
    tape_warmth,
)
from lib.melody import TICKS_PER_BEAT, add_note, write_events

BPM = 84
BARS = 12  # 48 beats @ 84 BPM = 34.2857 s


def _build_midi(seed: int = 4571) -> tuple[mido.MidiFile, float]:
    rng = random.Random(seed)
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(BPM)

    # 12 bars: dreamy indie lo-fi progression in D major / B minor
    prog = [
        # A (4 bars)
        (50, [62, 66, 69, 73]),  # Dmaj7
        (47, [59, 62, 66, 69]),  # Bm7
        (43, [59, 62, 66, 67]),  # Gmaj7
        (45, [57, 61, 64, 67]),  # A7sus/A7
        # B (4 bars)
        (50, [62, 64, 66, 73]),  # Dmaj9
        (49, [61, 64, 68, 71]),  # C#m7b5-ish / A/C#
        (47, [59, 62, 66, 73]),  # Bm9
        (45, [57, 62, 64, 69]),  # Asus4
        # A' (4 bars)
        (43, [59, 62, 66, 71]),  # Gmaj9
        (45, [57, 61, 64, 69]),  # A
        (47, [59, 62, 66, 69]),  # Bm7
        (45, [57, 61, 64, 67]),  # A7 -> resolves cleanly back to Dmaj7
    ]

    # Track 0: Warm Rhodes Electric Piano (GM 4)
    tr_ep = mido.MidiTrack()
    tr_ep.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_ep: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=4, time=0)),
        (0, mido.Message("control_change", channel=0, control=7, value=88, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=58, time=0)),
    ]

    # Track 1: Soft Warm Synth Pad (GM 89 Pad 2 Warm)
    tr_pad = mido.MidiTrack()
    ev_pad: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=1, program=89, time=0)),
        (0, mido.Message("control_change", channel=1, control=7, value=54, time=0)),
        (0, mido.Message("control_change", channel=1, control=10, value=64, time=0)),
    ]

    # Track 2: Delicate Glassy Arp / Celesta-Synth Pluck (GM 10 Music Box / 98 Crystal)
    tr_arp = mido.MidiTrack()
    ev_arp: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=2, program=98, time=0)),
        (0, mido.Message("control_change", channel=2, control=7, value=48, time=0)),
        (0, mido.Message("control_change", channel=2, control=10, value=78, time=0)),
    ]

    # Track 3: Soft Sub-Warm Synth Bass (GM 38 Synth Bass 1, very gentle)
    tr_bass = mido.MidiTrack()
    ev_bass: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=3, program=38, time=0)),
        (0, mido.Message("control_change", channel=3, control=7, value=62, time=0)),
        (0, mido.Message("control_change", channel=3, control=10, value=62, time=0)),
    ]

    d_pent = [69, 71, 74, 76, 78, 81, 83]

    for b_idx, (root, chord) in enumerate(prog):
        b0 = b_idx * 4.0

        # Sustained soft pad every bar
        for n in chord[:3]:
            add_note(ev_pad, 1, n, b0, 3.9, 46)

        # Gentle Rhodes comping: soft rolled chord on beat 1 + quiet syncopation on beat 2.5
        for k, n in enumerate(chord):
            add_note(ev_ep, 0, n, b0 + k * 0.025, 2.2, 58 + rng.randint(-4, 4))
        for k, n in enumerate(chord[1:]):
            add_note(ev_ep, 0, n, b0 + 2.5 + k * 0.02, 1.2, 46 + rng.randint(-3, 3))

        # Deep calm bass pulse on beat 1 and beat 3
        add_note(ev_bass, 3, root - 12 if root >= 48 else root, b0, 1.8, 66)
        add_note(ev_bass, 3, (root - 12 if root >= 48 else root) + 7, b0 + 2.5, 1.2, 52)

        # Sparse gentle crystalline arp sparkles (leave plenty of cool breathing room)
        arp_beats = [0.5, 1.5, 2.0, 3.0, 3.5]
        for j, ab in enumerate(arp_beats):
            if (b_idx + j) % 2 == 0 or rng.random() < 0.35:
                pitch = chord[j % len(chord)] + 12 if j % 2 == 0 else rng.choice(d_pent)
                add_note(ev_arp, 2, pitch, b0 + ab, 0.75, 48 + rng.randint(-5, 5))

    end_tick = int((BARS * 4.0 + 4.0) * TICKS_PER_BEAT)
    ev_ep.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))

    write_events(tr_ep, ev_ep)
    write_events(tr_pad, ev_pad)
    write_events(tr_arp, ev_arp)
    write_events(tr_bass, ev_bass)
    mid.tracks.extend([tr_ep, tr_pad, tr_arp, tr_bass])
    loop_s = BARS * 4.0 * 60.0 / BPM
    return mid, loop_s


def _screen_hum_bed(rng: np.random.Generator, n: int, loop_s: float) -> np.ndarray:
    """Gentle glowing-monitor / quiet server-room screen hum with slow rhythmic breathing pulse."""
    t = np.arange(n, dtype=np.float64) / SR
    # Integer cycles over loop_s so the hum & pulse wrap with zero phase click
    pulse_cycles = BARS * 2  # half-note gentle breathing pulse
    lfo = 0.72 + 0.28 * np.sin(2.0 * math.pi * pulse_cycles * t / loop_s)
    f_base = round(73.42 * loop_s) / loop_s  # D2-tinted gentle electrical glow
    f_hum = round(146.83 * loop_s) / loop_s
    hum = (
        0.55 * np.sin(2.0 * math.pi * f_base * t)
        + 0.30 * np.sin(2.0 * math.pi * f_hum * t + 0.4)
        + 0.12 * np.sin(2.0 * math.pi * (f_hum * 2.0) * t + 1.1)
    ) * lfo * 0.045

    air_l = bandpass(pink_noise(rng, n), 300.0, 2600.0, order=2) * 0.018 * lfo
    air_r = bandpass(pink_noise(rng, n), 300.0, 2600.0, order=2) * 0.018 * lfo
    out = np.zeros((n, 2), dtype=np.float64)
    out[:, 0] = hum + air_l
    out[:, 1] = hum * 0.96 + air_r
    return out


def build(out_path: str, preview_dir: str | None) -> dict:
    mid, loop_s = _build_midi(seed=4571)
    raw = render_midi(
        mid,
        gain=0.72,
        reverb=True,
        chorus=True,
        reverb_room=0.62,
        reverb_damp=0.42,
        reverb_level=0.48,
    )
    loop_samples = int(round(loop_s * SR))
    echoed = stereo_echo(raw, delay_l_s=0.357, delay_r_s=0.536, feedback=0.34, wet=0.28, damp_hz=2600.0)
    looped = make_seamless_loop(echoed, loop_samples, xfade_s=0.14)

    rng = np.random.default_rng(4571)
    hum = _screen_hum_bed(rng, loop_samples, loop_s)
    mixed = looped + hum
    warm = highpass(tape_warmth(mixed, drive=1.18, cutoff_hz=5800.0), 34.0, order=2)
    warm = make_seamless_loop(warm, loop_samples, xfade_s=0.06)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=True,
        title="music/online-world — Lo-Fi Synth & Screen-Hum Bed",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/online-world (subtle indie lo-fi synth bed & screen hum).",
        "frontend/public/sounds/music/online-world.ogg",
    )
    print(f"online-world: {build(args.out, args.preview)}")
