#!/usr/bin/env python3
"""music/co-op — Playful, slightly cheesy indie supermarket muzak loop for The Co-op:
breezy bossa-nova Rhodes chords, jaunty vibraphone & flute melody, walking finger bass,
and light brushed percussion through a warm ceiling-speaker EQ (~34.3 s seamless loop).

    python3 art/sound/co-op.py \
        --out frontend/public/sounds/music/co-op.ogg \
        [--preview docs/screenshots/sound/co-op]
"""

from __future__ import annotations

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mido

from lib.audio import (
    SR,
    export_sound,
    highpass,
    lowpass,
    make_seamless_loop,
    parse_args,
    render_midi,
    tape_warmth,
)
from lib.melody import TICKS_PER_BEAT, add_note, write_events

BPM = 112
BARS = 16  # 64 beats @ 112 BPM = 34.2857 s


def _build_midi(seed: int = 4572) -> tuple[mido.MidiFile, float]:
    rng = random.Random(seed)
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(BPM)

    # Breezy G-major supermarket bossa progression (16 bars: 8-bar A + 8-bar B)
    prog = [
        # A section
        ("Gmaj7", 43, [59, 62, 66, 67]),
        ("Gmaj7", 43, [59, 62, 66, 67]),
        ("Am7", 45, [60, 64, 67, 69]),
        ("D7", 50, [60, 62, 66, 69]),
        ("Bm7", 47, [59, 62, 66, 69]),
        ("E7", 40, [56, 59, 62, 64]),
        ("Am7", 45, [60, 64, 67, 69]),
        ("D7", 50, [60, 62, 66, 69]),
        # B section (cheery aisle-wander lift)
        ("Cmaj7", 48, [59, 60, 64, 67]),
        ("Cm6", 48, [60, 63, 67, 69]),
        ("Gmaj7", 43, [59, 62, 66, 67]),
        ("E7", 40, [56, 59, 62, 64]),
        ("Am7", 45, [60, 64, 67, 69]),
        ("D7", 50, [60, 62, 66, 69]),
        ("Gmaj7", 43, [59, 62, 66, 67]),
        ("D7", 50, [60, 62, 66, 69]),
    ]

    # Track 0: Electric Piano bossa comping (GM 5 Electric Piano 2 / DX cheesy charm)
    tr_ep = mido.MidiTrack()
    tr_ep.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_ep: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=5, time=0)),
        (0, mido.Message("control_change", channel=0, control=7, value=82, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=52, time=0)),
    ]

    # Track 1: Jaunty Vibraphone lead (GM 11)
    tr_vibe = mido.MidiTrack()
    ev_vibe: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=1, program=11, time=0)),
        (0, mido.Message("control_change", channel=1, control=7, value=94, time=0)),
        (0, mido.Message("control_change", channel=1, control=10, value=72, time=0)),
    ]

    # Track 2: Breezy Muzak Flute counter-phrases in B section (GM 73)
    tr_flute = mido.MidiTrack()
    ev_flute: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=2, program=73, time=0)),
        (0, mido.Message("control_change", channel=2, control=7, value=68, time=0)),
        (0, mido.Message("control_change", channel=2, control=10, value=56, time=0)),
    ]

    # Track 3: Smooth Electric Finger Bass (GM 33)
    tr_bass = mido.MidiTrack()
    ev_bass: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=3, program=33, time=0)),
        (0, mido.Message("control_change", channel=3, control=7, value=92, time=0)),
        (0, mido.Message("control_change", channel=3, control=10, value=64, time=0)),
    ]

    # Track 4: Light bossa percussion (channel 9, Brush Kit 40)
    tr_perc = mido.MidiTrack()
    ev_perc: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=9, program=40, time=0)),
        (0, mido.Message("control_change", channel=9, control=7, value=70, time=0)),
    ]

    # Catchy, slightly cheesy original 16-bar supermarket melody: (bar, beat, dur, pitch, vel)
    melody = [
        # Bars 0-3
        (0, 0.0, 0.75, 74, 84), (0, 1.0, 0.5, 76, 80), (0, 1.5, 1.0, 79, 88), (0, 3.0, 0.75, 78, 82),
        (1, 0.0, 1.25, 74, 84), (1, 1.5, 0.5, 71, 78), (1, 2.5, 1.0, 74, 82),
        (2, 0.0, 0.75, 72, 84), (2, 1.0, 0.5, 74, 80), (2, 1.5, 1.0, 76, 86), (2, 3.0, 0.75, 72, 78),
        (3, 0.0, 1.25, 69, 82), (3, 2.0, 0.5, 71, 78), (3, 2.5, 1.0, 72, 82),
        # Bars 4-7
        (4, 0.0, 0.75, 74, 84), (4, 1.0, 0.5, 78, 84), (4, 1.5, 1.25, 81, 90), (4, 3.0, 0.75, 79, 82),
        (5, 0.0, 1.0, 76, 84), (5, 1.5, 0.5, 74, 78), (5, 2.0, 1.5, 71, 82),
        (6, 0.0, 0.5, 72, 80), (6, 0.5, 0.5, 74, 82), (6, 1.0, 1.0, 76, 86), (6, 2.5, 1.0, 79, 88),
        (7, 0.0, 1.5, 78, 86), (7, 2.0, 0.5, 74, 78), (7, 2.5, 1.0, 72, 76),
        # Bars 8-11 (B section: sunlit special-offer jingle vibe)
        (8, 0.0, 1.0, 76, 86), (8, 1.0, 0.5, 79, 84), (8, 1.5, 1.25, 83, 90), (8, 3.0, 0.75, 81, 84),
        (9, 0.0, 1.0, 79, 84), (9, 1.5, 0.75, 75, 82), (9, 2.5, 1.25, 76, 84),
        (10, 0.0, 0.75, 74, 82), (10, 1.0, 0.5, 76, 80), (10, 1.5, 1.25, 79, 86), (10, 3.0, 0.75, 74, 78),
        (11, 0.0, 1.5, 71, 80), (11, 2.0, 0.5, 74, 78), (11, 2.5, 1.0, 76, 82),
        # Bars 12-15 (turnaround back to aisle 1)
        (12, 0.0, 0.75, 79, 86), (12, 1.0, 0.5, 76, 82), (12, 1.5, 1.0, 74, 84), (12, 3.0, 0.75, 72, 80),
        (13, 0.0, 1.0, 74, 82), (13, 1.5, 0.5, 72, 78), (13, 2.0, 1.5, 69, 80),
        (14, 0.0, 1.25, 71, 82), (14, 1.5, 0.5, 74, 82), (14, 2.0, 1.5, 79, 86),
        (15, 0.0, 0.75, 78, 82), (15, 1.0, 0.5, 76, 78), (15, 2.0, 1.25, 74, 80),
    ]

    for bar, beat, dur, pitch, vel in melody:
        t0 = bar * 4.0 + beat
        add_note(ev_vibe, 1, pitch, t0, dur, vel + rng.randint(-3, 3))
        if bar >= 8:
            # Breezy flute doubles the B-section melody softly for classic muzak lift
            add_note(ev_flute, 2, pitch, t0 + 0.01, dur * 0.95, max(40, vel - 14))

    for b_idx, (_name, root, chord) in enumerate(prog):
        b0 = b_idx * 4.0

        # Classic bossa nova clave comping on electric piano
        bossa_hits = [(0.0, 0.65, 64), (1.5, 0.55, 58), (3.0, 0.65, 62)] if b_idx % 2 == 0 else [(0.5, 0.55, 60), (2.0, 0.75, 64), (3.5, 0.4, 56)]
        for beat, dur, vel in bossa_hits:
            for k, n in enumerate(chord):
                add_note(ev_ep, 0, n, b0 + beat + k * 0.01, dur, vel + rng.randint(-3, 3))

        # Smooth bossa bass: root on 1, fifth on 2.5, fifth/root bounce on 3
        fifth = root + 7 if root + 7 <= 55 else root - 5
        add_note(ev_bass, 3, root, b0 + 0.0, 1.35, 86)
        add_note(ev_bass, 3, fifth, b0 + 1.5, 0.45, 72)
        add_note(ev_bass, 3, fifth, b0 + 2.0, 1.35, 82)
        add_note(ev_bass, 3, root, b0 + 3.5, 0.45, 74)

        # Light bossa percussion: 8th-note shaker (70), soft kick (36), cross-stick (37)
        for eighth in range(8):
            add_note(ev_perc, 9, 70, b0 + eighth * 0.5, 0.12, 46 if eighth % 2 == 0 else 38)
        for kb in (0.0, 1.5, 2.0, 3.5):
            add_note(ev_perc, 9, 36, b0 + kb, 0.2, 56 if kb in (0.0, 2.0) else 44)
        clave = (0.0, 1.5, 3.0) if b_idx % 2 == 0 else (0.5, 2.0)
        for cb in clave:
            add_note(ev_perc, 9, 37, b0 + cb, 0.15, 58)

    end_tick = int((BARS * 4.0 + 4.0) * TICKS_PER_BEAT)
    ev_ep.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))

    write_events(tr_ep, ev_ep)
    write_events(tr_vibe, ev_vibe)
    write_events(tr_flute, ev_flute)
    write_events(tr_bass, ev_bass)
    write_events(tr_perc, ev_perc)
    mid.tracks.extend([tr_ep, tr_vibe, tr_flute, tr_bass, tr_perc])
    loop_s = BARS * 4.0 * 60.0 / BPM
    return mid, loop_s


def build(out_path: str, preview_dir: str | None) -> dict:
    mid, loop_s = _build_midi(seed=4572)
    raw = render_midi(
        mid,
        gain=0.74,
        reverb=True,
        chorus=True,
        reverb_room=0.45,
        reverb_damp=0.55,
        reverb_level=0.38,
    )
    loop_samples = int(round(loop_s * SR))
    looped = make_seamless_loop(raw, loop_samples, xfade_s=0.10)
    # Gentle overhead supermarket PA speaker tone (warm mids, rolled-off sub & fizz)
    pa = highpass(lowpass(looped, 6400.0, order=2), 95.0, order=2)
    warm = tape_warmth(pa, drive=1.22, cutoff_hz=6200.0)
    warm = make_seamless_loop(warm, loop_samples, xfade_s=0.05)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=True,
        title="music/co-op — The Co-op Supermarket Muzak",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/co-op (playful indie supermarket muzak loop).",
        "frontend/public/sounds/music/co-op.ogg",
    )
    print(f"co-op: {build(args.out, args.preview)}")
