#!/usr/bin/env python3
"""music/murder-on-the-dance-floor — the party upstairs after the first show: an original disco
number for three crows (four to the floor, octave bass, chopped guitar, string stabs, and the
crows cawing the hook back). 120 BPM, 32 bars, 64 s loop: the dances (frontend three3d/dance.ts)
are four beats at the same speed. Only the title nods at anything: the tune is our own.

    python3 art/sound/murder-on-the-dance-floor.py \
        --out frontend/public/sounds/music/murder-on-the-dance-floor.ogg \
        [--preview docs/screenshots/sound/murder-on-the-dance-floor]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mido
import numpy as np

from lib.audio import SR, bandpass, export_sound, make_seamless_loop, parse_args, render_midi, tape_warmth
from lib.melody import TICKS_PER_BEAT, add_note, write_events

BPM = 120
BARS = 32
BEAT_S = 60 / BPM

# Eight bars of A minor, round four times: the bass root and the chord over it.
CHORDS: list[tuple[int, list[int]]] = [
    (33, [57, 60, 64, 67]),  # Am7
    (33, [57, 60, 64, 67]),  # Am7
    (38, [57, 60, 62, 65]),  # Dm7
    (38, [57, 60, 62, 65]),  # Dm7
    (41, [57, 60, 64, 65]),  # Fmaj7
    (36, [55, 60, 64, 67]),  # C
    (35, [57, 59, 62, 65]),  # Bm7b5
    (40, [56, 59, 62, 64]),  # E7
]

# The strings' hook over two rounds of four bars: (beat, length, pitch).
HOOK: list[tuple[float, float, int]] = [
    (0.0, 0.5, 76), (0.5, 0.5, 76), (1.5, 0.5, 72), (2.0, 1.5, 74), (4.5, 0.5, 72), (5.0, 0.5, 71), (5.5, 1.5, 69),
    (8.0, 0.5, 77), (8.5, 0.5, 77), (9.5, 0.5, 74), (10.0, 1.5, 76), (12.5, 0.5, 74), (13.0, 0.5, 72), (13.5, 1.0, 74),
    (16.0, 0.5, 81), (16.5, 0.5, 79), (17.5, 0.5, 77), (18.0, 1.5, 76), (20.0, 0.5, 79), (20.5, 0.5, 76), (21.5, 1.5, 72),
    (24.0, 0.5, 74), (24.5, 0.5, 77), (25.5, 0.5, 74), (26.0, 1.5, 71), (28.0, 0.5, 76), (28.5, 0.5, 74), (29.0, 0.5, 71), (29.5, 1.5, 68),
]  # fmt: skip

# Where the crows answer, in beats of each eight bars.
CAWS = (7.0, 7.5, 15.0, 15.5, 23.0, 23.5, 31.0, 31.5)


def score() -> mido.MidiFile:
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    bass, guitar, strings, keys, brass, drums = 0, 1, 2, 3, 4, 9
    head = mido.MidiTrack()
    head.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
    mid.tracks.append(head)
    ev: list[tuple[int, mido.Message]] = []
    for channel, program, volume, pan in (
        (bass, 33, 112, 64), (guitar, 28, 74, 92), (strings, 48, 92, 54), (keys, 4, 70, 38), (brass, 61, 78, 76), (drums, 0, 112, 64),
    ):  # fmt: skip
        if channel != drums:
            ev.append((0, mido.Message("program_change", channel=channel, program=program)))
        ev.append((0, mido.Message("control_change", channel=channel, control=7, value=volume)))
        ev.append((0, mido.Message("control_change", channel=channel, control=10, value=pan)))

    for bar in range(BARS):
        at = bar * 4
        part = bar // 8  # 0 the groove, 1 the hook, 2 a breakdown, 3 the hook with everybody in
        root, chord = CHORDS[bar % 8]
        for beat in range(4):
            if part != 2 or bar % 8 >= 4:
                add_note(ev, drums, 36, at + beat, 0.2, 112)
            if beat % 2 == 1:
                add_note(ev, drums, 39 if part == 2 else 38, at + beat, 0.2, 98)
                add_note(ev, drums, 39, at + beat, 0.2, 72)
            add_note(ev, drums, 42, at + beat, 0.1, 54)
            add_note(ev, drums, 46, at + beat + 0.5, 0.25, 74)
            for q in (0.25, 0.75):
                add_note(ev, drums, 42, at + beat + q, 0.1, 38)
            # The bass in octaves, walking up into the next bar.
            add_note(ev, bass, root, at + beat, 0.4, 104)
            high = root + 12 if beat < 3 else root + (10 if bar % 2 else 7)
            add_note(ev, bass, high, at + beat + 0.5, 0.35, 94)
        if bar % 8 == 0:
            add_note(ev, drums, 49, at, 1.5, 84)
        if bar % 8 == 7:
            for i in range(8):
                add_note(ev, drums, 45 if i < 4 else 41, at + 2 + i * 0.25, 0.2, 70 + 5 * i)
        # Chopped guitar on the sixteenths.
        for q, vel in ((0.5, 78), (0.75, 52), (1.5, 80), (2.25, 56), (2.5, 78), (3.5, 82), (3.75, 54)):
            for note in chord[1:]:
                add_note(ev, guitar, note + 12, at + q, 0.12, vel)
        for note in chord:
            add_note(ev, keys, note, at + 0.5 if part == 2 else at, 3.2 if part == 2 else 1.4, 62)
        if part in (0, 3):
            for q in (0.0, 1.5):
                for note in chord[1:]:
                    add_note(ev, brass, note + (12 if part == 3 else 0), at + q, 0.22, 86)
        if part == 2:
            for note in chord:
                add_note(ev, strings, note + 12, at, 3.9, 52 + 4 * (bar % 8))
    for part in (1, 3):
        for beat, length, pitch in HOOK:
            add_note(ev, strings, pitch, part * 32 + beat, length * 0.95, 98)
            add_note(ev, strings, pitch + (12 if part == 3 else -12), part * 32 + beat, length * 0.95, 74)
    track = mido.MidiTrack()
    write_events(track, ev)
    mid.tracks.append(track)
    return mid


def caw(rng: np.random.Generator, pitch: float) -> np.ndarray:
    """One crow, on the beat: a rasping buzz that opens and falls."""
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    fall = pitch * (1.12 - 0.42 * t / t[-1])
    phase = 2 * np.pi * np.cumsum(fall * (1 + 0.02 * np.sin(2 * np.pi * 62 * t))) / SR
    buzz = sum(np.sin(k * phase) / k**0.6 for k in range(1, 14))
    rasp = buzz * (0.62 + 0.38 * np.sign(np.sin(2 * np.pi * 74 * t))) + 1.1 * rng.standard_normal(n)
    voice = bandpass(rasp, 780, 1500) + 0.6 * bandpass(rasp, 1900, 3100)
    env = np.minimum(1, t / 0.025) * np.exp(-((t / 0.24) ** 3))
    out = voice * env
    return out / np.max(np.abs(out))


def crows(length: int) -> np.ndarray:
    rng = np.random.default_rng(1221)
    out = np.zeros((length, 2))
    # One crow, then two, then all three, each from its own side of the floor.
    voices = ((430.0, 0.25), (520.0, 0.75), (350.0, 0.5))
    for part, many in ((0, 1), (1, 2), (3, 3)):
        for beat in CAWS:
            for pitch, pan in voices[:many]:
                at = int((part * 32 + beat) * BEAT_S * SR) + int(rng.integers(0, 500))
                sound = caw(rng, pitch * rng.uniform(0.97, 1.03)) * 0.16
                end = min(length, at + len(sound))
                out[at:end, 0] += sound[: end - at] * (1 - pan)
                out[at:end, 1] += sound[: end - at] * pan
    return out


def build(out_path: str, preview_dir: str | None) -> dict:
    loop = int(round(BARS * 4 * BEAT_S * SR))
    raw = render_midi(score(), gain=0.6, reverb=True, reverb_room=0.42, reverb_damp=0.5, reverb_level=0.3)
    band = make_seamless_loop(raw, loop, xfade_s=0.05)
    band = band / np.max(np.abs(band)) * 0.8
    mixed = tape_warmth(band + crows(loop), drive=1.25, cutoff_hz=11000.0)
    mixed = make_seamless_loop(mixed, loop, xfade_s=0.02)
    return export_sound(
        mixed,
        out_path,
        kind="music",
        loop=True,
        title="music/murder-on-the-dance-floor — The Party Upstairs",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/murder-on-the-dance-floor (the party upstairs at The Three Crows).",
        "frontend/public/sounds/music/murder-on-the-dance-floor.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"murder-on-the-dance-floor: {metrics}")
