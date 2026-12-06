#!/usr/bin/env python3
"""music/stolen-song — Bark Anthony's stolen stage rendition of the Song Master's EXACT same
8-bar melody (`STOLEN_MELODY`), cranked through a distorted electric guitar, punchy rock bass,
and driving pub-basement drums (~21 s one-shot).

    python3 art/sound/stolen-song.py \
        --out frontend/public/sounds/music/stolen-song.ogg \
        [--preview docs/screenshots/sound/stolen-song]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mido
import numpy as np

from lib.audio import SR, bandpass, export_sound, parse_args, render_midi, tape_warmth
from lib.melody import (
    STOLEN_BARS,
    STOLEN_BPM,
    STOLEN_CHORDS,
    STOLEN_MELODY,
    TICKS_PER_BEAT,
    add_note,
    write_events,
)


def build_guitar_midi() -> tuple[mido.MidiFile, float]:
    """Lead + rhythm distorted electric guitar playing the exact STOLEN_MELODY."""
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(STOLEN_BPM)

    # Track 0: Lead Distortion Guitar (GM 30) playing STOLEN_MELODY verbatim!
    tr_lead = mido.MidiTrack()
    tr_lead.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_l: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=30, time=0)),
        (0, mido.Message("control_change", channel=0, control=7, value=118, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=62, time=0)),
    ]
    for start_b, dur_b, pitch, vel in STOLEN_MELODY:
        add_note(ev_l, 0, pitch, start_b, dur_b * 0.96, min(127, vel + 12))

    # Track 1: Overdriven Rhythm Power Chords (GM 29)
    tr_rhy = mido.MidiTrack()
    ev_r: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=1, program=29, time=0)),
        (0, mido.Message("control_change", channel=1, control=7, value=86, time=0)),
        (0, mido.Message("control_change", channel=1, control=10, value=48, time=0)),
    ]
    for b_idx, (root, _notes) in enumerate(STOLEN_CHORDS):
        b0 = b_idx * 4.0
        if b_idx == 6:
            for off, r in ((0.0, 41), (1.0, 41), (2.0, 40), (3.0, 40)):
                for n in (r + 12, r + 19):
                    add_note(ev_r, 1, n, b0 + off, 0.85, 92)
        elif b_idx == 7:
            for n in (45 + 12, 45 + 19, 45 + 24):
                add_note(ev_r, 1, n, b0 + 0.0, 3.6, 108)
        else:
            for beat in (0.0, 1.5, 2.5, 3.5):
                for n in (root + 12, root + 19):
                    add_note(ev_r, 1, n, b0 + beat, 0.75 if beat in (0.0, 2.5) else 0.45, 88)

    end_tick = int((STOLEN_BARS * 4.0 + 3.0) * TICKS_PER_BEAT)
    ev_l.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))
    write_events(tr_lead, ev_l)
    write_events(tr_rhy, ev_r)
    mid.tracks.extend([tr_lead, tr_rhy])
    total_s = STOLEN_BARS * 4.0 * 60.0 / STOLEN_BPM + 1.5
    return mid, total_s


def build_rhythm_section_midi() -> mido.MidiFile:
    """Picked Electric Bass (GM 34) + driving basement Rock Kit (ch 9)."""
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(STOLEN_BPM)

    tr_bass = mido.MidiTrack()
    tr_bass.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_b: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=2, program=34, time=0)),
        (0, mido.Message("control_change", channel=2, control=7, value=104, time=0)),
    ]

    tr_drums = mido.MidiTrack()
    ev_d: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=9, program=0, time=0)),
        (0, mido.Message("control_change", channel=9, control=7, value=98, time=0)),
    ]

    for b_idx, (root, _notes) in enumerate(STOLEN_CHORDS):
        b0 = b_idx * 4.0
        if b_idx == 7:
            add_note(ev_b, 2, 45, b0, 3.6, 110)
            add_note(ev_d, 9, 49, b0, 1.5, 108)  # crash cymbal
            add_note(ev_d, 9, 36, b0, 0.5, 110)
        else:
            for eighth in range(8):
                r = (40 if eighth >= 4 else 41) if b_idx == 6 else root
                add_note(ev_b, 2, r, b0 + eighth * 0.5, 0.42, 96 if eighth % 2 == 0 else 82)
            for beat in range(4):
                add_note(ev_d, 9, 42, b0 + beat, 0.25, 76)
                add_note(ev_d, 9, 42, b0 + beat + 0.5, 0.25, 62)
            add_note(ev_d, 9, 36, b0 + 0.0, 0.3, 104)
            add_note(ev_d, 9, 38, b0 + 1.0, 0.3, 102)
            add_note(ev_d, 9, 36, b0 + 2.0, 0.3, 100)
            add_note(ev_d, 9, 36, b0 + 2.5, 0.3, 86)
            add_note(ev_d, 9, 38, b0 + 3.0, 0.3, 104)
            if b_idx in (0, 4):
                add_note(ev_d, 9, 49, b0 + 0.0, 1.2, 92)
            if b_idx == 6:
                # Snare build into bar 8 finale
                for f in (3.0, 3.25, 3.5, 3.75):
                    add_note(ev_d, 9, 38, b0 + f, 0.2, 94)

    end_tick = int((STOLEN_BARS * 4.0 + 3.0) * TICKS_PER_BEAT)
    ev_b.append((end_tick, mido.Message("control_change", channel=2, control=123, value=0)))
    write_events(tr_bass, ev_b)
    write_events(tr_drums, ev_d)
    mid.tracks.extend([tr_bass, tr_drums])
    return mid


def build(out_path: str, preview_dir: str | None) -> dict:
    gtr_mid, total_s = build_guitar_midi()
    rhy_mid = build_rhythm_section_midi()

    gtr_raw = render_midi(gtr_mid, gain=0.80, reverb=True, reverb_room=0.45, reverb_level=0.30)
    rhy_raw = render_midi(rhy_mid, gain=0.72, reverb=True, reverb_room=0.38, reverb_level=0.25)

    n = min(len(gtr_raw), len(rhy_raw), int(round(total_s * SR)))
    # Warm indie-rock tube amp overdrive & 12" cabinet shaping on the electric guitars!
    gtr = np.tanh(gtr_raw[:n] * 2.2) * 0.58
    gtr = bandpass(gtr, 110.0, 5200.0, order=2)

    mixed = gtr * 0.68 + rhy_raw[:n] * 1.05
    fade = min(int(0.8 * SR), n // 4)
    mixed[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    warm = tape_warmth(mixed, drive=1.18, cutoff_hz=7600.0)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=False,
        title="music/stolen-song — Bark Anthony's Distorted Stolen Song",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/stolen-song (Bark Anthony's distorted electric version of the stolen tune).",
        "frontend/public/sounds/music/stolen-song.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"stolen-song: {metrics}")
