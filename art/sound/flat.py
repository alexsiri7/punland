#!/usr/bin/env python3
"""music/flat — Warm, distant solo acoustic piano motif for the Song Master's flat:
contemplative, intimate upright-flat piano phrases in A minor / C major with gentle room
reverb and unhurried rests (~37.9 s seamless loop at 76 BPM).

    python3 art/sound/flat.py \
        --out frontend/public/sounds/music/flat.ogg \
        [--preview docs/screenshots/sound/flat]
"""

from __future__ import annotations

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
    make_seamless_loop,
    parse_args,
    pink_noise,
    render_midi,
    tape_warmth,
)
from lib.melody import TICKS_PER_BEAT, add_note, write_events

BPM = 76
BARS = 12  # 48 beats @ 76 BPM = 37.8947 s


def _build_midi(seed: int = 4573) -> tuple[mido.MidiFile, float]:
    rng = random.Random(seed)
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(BPM)

    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=0, time=0)),  # Acoustic Grand Piano
        (0, mido.Message("control_change", channel=0, control=7, value=96, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=60, time=0)),
    ]

    # Left-hand warm arpeggiated accompaniment (12 bars, A minor / C major / F / G)
    chords = [
        (45, [52, 57, 60]),  # Bar 0: Am
        (41, [48, 53, 57]),  # Bar 1: Fmaj7-ish
        (48, [55, 60, 64]),  # Bar 2: C
        (43, [50, 55, 59]),  # Bar 3: G
        (45, [52, 57, 60]),  # Bar 4: Am
        (50, [57, 62, 65]),  # Bar 5: Dm
        (41, [48, 53, 57]),  # Bar 6: F
        (40, [47, 52, 56]),  # Bar 7: E
        (45, [52, 57, 60]),  # Bar 8: Am
        (41, [48, 53, 57]),  # Bar 9: F
        (50, [53, 57, 62]),  # Bar 10: Dm7
        (40, [47, 52, 59]),  # Bar 11: E7sus -> Am
    ]

    for b_idx, (bass, voicing) in enumerate(chords):
        b0 = b_idx * 4.0
        # Gentle sustain pedal per bar
        ev.append((int(b0 * TICKS_PER_BEAT), mido.Message("control_change", channel=0, control=64, value=100)))
        ev.append((int((b0 + 3.85) * TICKS_PER_BEAT), mido.Message("control_change", channel=0, control=64, value=0)))

        # Unhurried left-hand broken chord
        add_note(ev, 0, bass, b0 + 0.0, 2.2, 54 + rng.randint(-3, 3))
        add_note(ev, 0, voicing[0], b0 + 0.5, 1.5, 48 + rng.randint(-3, 3))
        add_note(ev, 0, voicing[1], b0 + 1.0, 1.4, 50 + rng.randint(-3, 3))
        add_note(ev, 0, voicing[2], b0 + 2.0, 1.6, 48 + rng.randint(-3, 3))
        if b_idx % 2 == 0:
            add_note(ev, 0, voicing[1], b0 + 3.0, 0.9, 44 + rng.randint(-3, 3))

    # Sparse, lyrical right-hand solo piano motif (with warm phrasing & space)
    motif = [
        # Phrase 1 (bars 0-3)
        (0, 1.0, 1.2, 69, 64), (0, 2.5, 1.4, 72, 68),
        (1, 0.0, 1.8, 76, 70), (1, 2.0, 1.5, 74, 64),
        (2, 0.0, 1.2, 72, 66), (2, 1.5, 1.0, 74, 64), (2, 2.5, 1.4, 76, 68),
        (3, 0.0, 2.2, 71, 62), (3, 2.5, 1.2, 67, 56),
        # Phrase 2 (bars 4-7)
        (4, 0.5, 1.0, 69, 64), (4, 1.5, 1.0, 72, 66), (4, 2.5, 1.5, 79, 72),
        (5, 0.0, 1.5, 77, 68), (5, 1.5, 1.0, 76, 64), (5, 2.5, 1.4, 74, 64),
        (6, 0.5, 1.4, 72, 62), (6, 2.0, 1.6, 69, 60),
        (7, 0.0, 2.4, 68, 58), (7, 3.0, 0.9, 71, 56),
        # Phrase 3 (bars 8-11: tender resolution)
        (8, 0.0, 1.6, 72, 66), (8, 2.0, 1.6, 76, 68),
        (9, 0.0, 1.2, 74, 64), (9, 1.5, 1.0, 72, 62), (9, 2.5, 1.4, 69, 60),
        (10, 0.5, 1.5, 65, 58), (10, 2.0, 1.6, 69, 60),
        (11, 0.0, 2.4, 64, 56), (11, 2.75, 1.1, 67, 52),
    ]
    for bar, beat, dur, pitch, vel in motif:
        jitter = rng.uniform(-0.02, 0.02)
        add_note(ev, 0, pitch, max(0.0, bar * 4.0 + beat + jitter), dur, vel + rng.randint(-3, 3))

    end_tick = int((BARS * 4.0 + 5.0) * TICKS_PER_BEAT)
    ev.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))

    write_events(tr, ev)
    mid.tracks.append(tr)
    loop_s = BARS * 4.0 * 60.0 / BPM
    return mid, loop_s


def build(out_path: str, preview_dir: str | None) -> dict:
    mid, loop_s = _build_midi(seed=4573)
    raw = render_midi(
        mid,
        gain=0.74,
        reverb=True,
        reverb_room=0.68,
        reverb_damp=0.58,
        reverb_level=0.55,
    )
    loop_samples = int(round(loop_s * SR))
    looped = make_seamless_loop(raw, loop_samples, xfade_s=0.16)

    # Tiny warm flat room air so the piano feels nestled in an upstairs room
    rng = np.random.default_rng(4573)
    room_l = bandpass(pink_noise(rng, loop_samples), 180.0, 1800.0, order=2) * 0.008
    room_r = bandpass(pink_noise(rng, loop_samples), 180.0, 1800.0, order=2) * 0.008
    mixed = looped + np.stack([room_l, room_r], axis=1)

    # Slightly distant, mellow upright-flat tone
    warm = highpass(tape_warmth(mixed, drive=1.18, cutoff_hz=5400.0), 36.0, order=2)
    warm = make_seamless_loop(warm, loop_samples, xfade_s=0.06)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=True,
        title="music/flat — Song Master's Distant Solo Piano",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/flat (warm distant solo acoustic piano motif).",
        "frontend/public/sounds/music/flat.ogg",
    )
    print(f"flat: {build(args.out, args.preview)}")
