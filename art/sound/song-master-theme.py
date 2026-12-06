#!/usr/bin/env python3
"""music/song-master-theme — The original, singable 8-bar melody taught by the Song Master
on warm fingerpicked acoustic guitar (~21 s one-shot). Shares `STOLEN_MELODY` with
`music/stolen-song` so players recognise it instantly when Bark Anthony steals it on stage.

    python3 art/sound/song-master-theme.py \
        --out frontend/public/sounds/music/song-master-theme.ogg \
        [--preview docs/screenshots/sound/song-master-theme]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mido
import numpy as np

from lib.audio import SR, export_sound, parse_args, render_midi, tape_warmth
from lib.melody import (
    STOLEN_BARS,
    STOLEN_BPM,
    STOLEN_CHORDS,
    STOLEN_MELODY,
    TICKS_PER_BEAT,
    add_note,
    write_events,
)


def build_midi() -> tuple[mido.MidiFile, float]:
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(STOLEN_BPM)

    # Track 0: Warm Steel-String Acoustic Guitar melody (GM 25)
    tr_mel = mido.MidiTrack()
    tr_mel.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_m: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=25, time=0)),
        (0, mido.Message("control_change", channel=0, control=7, value=112, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=60, time=0)),
    ]
    for start_b, dur_b, pitch, vel in STOLEN_MELODY:
        add_note(ev_m, 0, pitch, start_b, dur_b * 0.95, vel)

    # Track 1: Gentle fingerpicked Nylon Guitar accompaniment chords (GM 24)
    tr_acc = mido.MidiTrack()
    ev_a: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=1, program=24, time=0)),
        (0, mido.Message("control_change", channel=1, control=7, value=82, time=0)),
        (0, mido.Message("control_change", channel=1, control=10, value=70, time=0)),
    ]
    for b_idx, (root, notes) in enumerate(STOLEN_CHORDS):
        b0 = b_idx * 4.0
        if b_idx == 6:
            # Bar 7: F on beats 0..2, E7 turnaround on beats 2..4
            add_note(ev_a, 1, 41, b0 + 0.0, 1.8, 76)
            for k, n in enumerate([53, 57, 60]):
                add_note(ev_a, 1, n, b0 + 0.5 + k * 0.45, 0.9, 64)
            add_note(ev_a, 1, 40, b0 + 2.0, 1.8, 78)
            for k, n in enumerate([52, 56, 59]):
                add_note(ev_a, 1, n, b0 + 2.5 + k * 0.45, 0.9, 66)
        elif b_idx == 7:
            # Final bar: warm rolled Am chord ringing out cleanly
            add_note(ev_a, 1, 45, b0 + 0.0, 3.6, 82)
            for k, n in enumerate([52, 57, 60, 64]):
                add_note(ev_a, 1, n, b0 + 0.05 + k * 0.06, 3.4, 72)
        else:
            # Classic acoustic fingerpicking arpeggio (root, low-mid, high, mid)
            add_note(ev_a, 1, root, b0 + 0.0, 1.8, 76)
            add_note(ev_a, 1, notes[0], b0 + 0.5, 0.9, 62)
            add_note(ev_a, 1, notes[1], b0 + 1.0, 0.9, 64)
            add_note(ev_a, 1, notes[2], b0 + 1.5, 0.9, 66)
            add_note(ev_a, 1, root + 7, b0 + 2.0, 1.6, 70)
            add_note(ev_a, 1, notes[1], b0 + 2.5, 0.9, 62)
            add_note(ev_a, 1, notes[2], b0 + 3.0, 0.9, 64)
            add_note(ev_a, 1, notes[0], b0 + 3.5, 0.5, 58)

    end_tick = int((STOLEN_BARS * 4.0 + 3.0) * TICKS_PER_BEAT)
    ev_m.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))

    write_events(tr_mel, ev_m)
    write_events(tr_acc, ev_a)
    mid.tracks.extend([tr_mel, tr_acc])
    total_s = STOLEN_BARS * 4.0 * 60.0 / STOLEN_BPM + 1.5
    return mid, total_s


def build(out_path: str, preview_dir: str | None) -> dict:
    mid, total_s = build_midi()
    raw = render_midi(mid, gain=0.80, reverb=True, reverb_room=0.40, reverb_damp=0.50, reverb_level=0.35)
    n = min(len(raw), int(round(total_s * SR)))
    audio = raw[:n].copy()
    # Gentle fade-out over last 0.8 s so the final acoustic ring-out ends cleanly
    fade = min(int(0.8 * SR), n // 4)
    audio[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    warm = tape_warmth(audio, drive=1.18, cutoff_hz=9200.0)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=False,
        title="music/song-master-theme — Song Master's 8-Bar Acoustic Lesson",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/song-master-theme (Song Master's 8-bar acoustic guitar tune).",
        "frontend/public/sounds/music/song-master-theme.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"song-master-theme: {metrics}")
