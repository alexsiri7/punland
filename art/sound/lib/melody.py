"""Shared original Punland melodies and MIDI helpers.

- `STOLEN_MELODY`: the original, singable 8-bar tune taught by the Song Master
  (`music/song-master-theme`, acoustic guitar) and stolen on stage by Bark Anthony
  (`music/stolen-song`, distorted electric guitar).
- `build_pub_midi` / `build_busker_midi`: shared MIDI builders so `music/dream` can
  render, slow down, reverse, and smear the actual pub and busker themes.
"""

from __future__ import annotations

import random
import mido

TICKS_PER_BEAT = 480


def write_events(track: mido.MidiTrack, events: list[tuple[int, mido.Message]]) -> None:
    """Sort (abs_tick, msg) pairs and append as delta-timed MIDI messages."""
    events.sort(key=lambda e: (e[0], 0 if e[1].type == "program_change" else (1 if e[1].type == "note_off" else 2)))
    last = 0
    for tick, msg in events:
        msg.time = max(0, tick - last)
        track.append(msg)
        last = tick


def add_note(
    events: list[tuple[int, mido.Message]],
    channel: int,
    pitch: int,
    start_beat: float,
    dur_beats: float,
    vel: int,
) -> None:
    t0 = int(round(start_beat * TICKS_PER_BEAT))
    t1 = max(t0 + 10, int(round((start_beat + dur_beats) * TICKS_PER_BEAT)))
    v = max(1, min(127, vel))
    events.append((t0, mido.Message("note_on", channel=channel, note=pitch, velocity=v)))
    events.append((t1, mido.Message("note_off", channel=channel, note=pitch, velocity=0)))


# ---------------------------------------------------------------------------
# THE STOLEN SONG: original, singable 8-bar melody in A minor / C major (96 BPM)
# Each tuple: (start_beat, dur_beats, midi_pitch, velocity)
# 8 bars = 32 beats = 20.0 s at 96 BPM.
# ---------------------------------------------------------------------------
STOLEN_BPM = 96
STOLEN_BARS = 8

STOLEN_MELODY: list[tuple[float, float, int, int]] = [
    # Bar 1 (Am): iconic rising call — A4, C5, D5, E5---
    (0.0, 0.5, 69, 92),
    (0.5, 0.5, 72, 96),
    (1.0, 0.5, 74, 98),
    (1.5, 1.5, 76, 106),
    (3.0, 0.5, 74, 92),
    (3.5, 0.5, 72, 90),
    # Bar 2 (F): warm playful bounce — A4, C5, G5, E5--
    (4.0, 0.75, 69, 94),
    (4.75, 0.75, 72, 96),
    (5.5, 1.0, 79, 108),
    (6.5, 1.25, 76, 98),
    # Bar 3 (C): sunny answer — E5, D5, C5, D5, E5--
    (8.0, 0.5, 76, 96),
    (8.5, 0.5, 74, 94),
    (9.0, 0.75, 72, 100),
    (9.75, 0.75, 74, 96),
    (10.5, 1.25, 76, 104),
    # Bar 4 (G): wistful turnaround — D5, C5, B4, G4--
    (12.0, 0.5, 74, 94),
    (12.5, 0.5, 72, 92),
    (13.0, 1.0, 71, 98),
    (14.0, 1.5, 67, 88),
    # Bar 5 (Am): hook returns higher — A4, C5, E5, A5---
    (16.0, 0.5, 69, 96),
    (16.5, 0.5, 72, 100),
    (17.0, 0.5, 76, 104),
    (17.5, 1.5, 81, 112),
    (19.0, 0.5, 79, 102),
    (19.5, 0.5, 76, 98),
    # Bar 6 (Dm): expressive step-down — F5, E5, D5, C5, D5--
    (20.0, 0.75, 77, 104),
    (20.75, 0.75, 76, 100),
    (21.5, 0.75, 74, 102),
    (22.25, 0.5, 72, 94),
    (22.75, 1.0, 74, 98),
    # Bar 7 (F -> E7): climactic climb — C5, D5, E5, G#5--
    (24.0, 0.5, 72, 98),
    (24.5, 0.5, 74, 100),
    (25.0, 1.0, 76, 106),
    (26.0, 1.75, 80, 110),
    # Bar 8 (Am): unmistakable triumphant resolution — A5, E5, C5, A4---
    (28.0, 0.75, 81, 112),
    (28.75, 0.5, 76, 98),
    (29.25, 0.5, 72, 96),
    (29.75, 2.25, 69, 104),
]

# Chord roots & voicings per bar for STOLEN_MELODY
STOLEN_CHORDS: list[tuple[int, list[int]]] = [
    (45, [57, 60, 64]),  # Bar 1: Am
    (41, [53, 57, 60]),  # Bar 2: F
    (48, [55, 60, 64]),  # Bar 3: C
    (43, [55, 59, 62]),  # Bar 4: G
    (45, [57, 60, 64]),  # Bar 5: Am
    (50, [57, 62, 65]),  # Bar 6: Dm
    (41, [53, 57, 60]),  # Bar 7a (beats 0..2): F -> handled with E7 on beats 2..4
    (45, [57, 60, 64]),  # Bar 8: Am
]


# ---------------------------------------------------------------------------
# PUB JUKEBOX: warm swung indie-dusk shuffle (F major, 96 BPM, 28 bars = 70.0 s)
# ---------------------------------------------------------------------------
PUB_BPM = 96
PUB_BARS = 28


def build_pub_midi(bars: int = PUB_BARS, seed: int = 4091) -> tuple[mido.MidiFile, float]:
    """Build a warm, swung pub jukebox shuffle: piano, upright bass, brushed drums."""
    rng = random.Random(seed)
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(PUB_BPM)

    # Chord progression (28 bars = 12-bar A + 8-bar B bridge + 8-bar A' return)
    prog = [
        # A section (12 bars)
        ("F7", 41, [57, 60, 63, 65]),
        ("F7", 41, [57, 60, 63, 65]),
        ("Bb7", 46, [56, 58, 62, 65]),
        ("Bb7", 46, [56, 58, 62, 65]),
        ("F7", 41, [57, 60, 63, 65]),
        ("D7", 50, [57, 60, 62, 66]),
        ("Gm7", 43, [58, 62, 65, 67]),
        ("C7", 48, [58, 60, 64, 67]),
        ("F7", 41, [57, 60, 63, 65]),
        ("Bb7", 46, [56, 58, 62, 65]),
        ("F7", 41, [57, 60, 63, 65]),
        ("C7", 48, [58, 60, 64, 67]),
        # B bridge (8 bars)
        ("Dm7", 50, [57, 60, 62, 65]),
        ("Dm7", 50, [57, 60, 62, 65]),
        ("Gm7", 43, [58, 62, 65, 67]),
        ("C7", 48, [58, 60, 64, 67]),
        ("Fmaj7", 41, [57, 60, 64, 65]),
        ("D7", 50, [57, 60, 62, 66]),
        ("G7", 43, [59, 62, 65, 67]),
        ("C7", 48, [58, 60, 64, 67]),
        # A' return (8 bars)
        ("F7", 41, [57, 60, 63, 65]),
        ("Bb7", 46, [56, 58, 62, 65]),
        ("F7", 41, [57, 60, 63, 65]),
        ("D7", 50, [57, 60, 62, 66]),
        ("Gm7", 43, [58, 62, 65, 67]),
        ("C7", 48, [58, 60, 64, 67]),
        ("F7", 41, [57, 60, 63, 65]),
        ("C7", 48, [58, 60, 64, 67]),
    ][:bars]

    # Track 0: Tempo + Piano comping & warm jukebox melody (GM 3 Honky-Tonk / 0 Acoustic Grand)
    tr_piano = mido.MidiTrack()
    tr_piano.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_p: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=0, time=0)),
        (0, mido.Message("control_change", channel=0, control=7, value=100, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=54, time=0)),
    ]

    # Track 1: Upright Acoustic Bass (GM 32)
    tr_bass = mido.MidiTrack()
    ev_b: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=1, program=32, time=0)),
        (0, mido.Message("control_change", channel=1, control=7, value=108, time=0)),
        (0, mido.Message("control_change", channel=1, control=10, value=66, time=0)),
    ]

    # Track 2: Brushed Drums (channel 9, program 40 Brush Kit)
    tr_drums = mido.MidiTrack()
    ev_d: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=9, program=40, time=0)),
        (0, mido.Message("control_change", channel=9, control=7, value=82, time=0)),
    ]

    # Track 3: Warm Vibraphone / Electric Piano pad melody layer (GM 11 Vibraphone, soft)
    tr_vibe = mido.MidiTrack()
    ev_v: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=2, program=11, time=0)),
        (0, mido.Message("control_change", channel=2, control=7, value=64, time=0)),
        (0, mido.Message("control_change", channel=2, control=10, value=78, time=0)),
    ]

    # Original smoky pub piano motifs per bar index (relative to F major pentatonic/blues)
    f_blues = [65, 67, 68, 69, 72, 74, 77, 79]
    swing = 2.0 / 3.0

    for b_idx, (name, root, chord) in enumerate(prog):
        b0 = b_idx * 4.0
        next_root = prog[(b_idx + 1) % len(prog)][1]

        # Piano comping: swung bar-room shuffle chords
        for beat, dur, vel in [(0.0, 0.9, 68), (1.0 + swing, 0.55, 62), (3.0, 0.7, 64)]:
            for k, n in enumerate(chord):
                add_note(ev_p, 0, n, b0 + beat + k * 0.015, dur, vel + rng.randint(-4, 4))

        # Walking upright bass (root, 3rd/5th, 5th/6th, chromatic approach to next root)
        walk = [
            root,
            root + (3 if "m" in name else 4),
            root + 7,
            next_root + (-1 if next_root > root else 1),
        ]
        for step, bn in enumerate(walk):
            bn_clamped = bn if bn <= 55 else bn - 12
            add_note(ev_b, 1, bn_clamped, b0 + step, 0.92, 92 if step in (0, 2) else 80)

        # Brushed drum shuffle (kick 36 soft, brush snare 38/40, ride/hat 51/42 swung)
        for beat in range(4):
            t_b = b0 + beat
            add_note(ev_d, 9, 51, t_b, 0.3, 56 if beat in (0, 2) else 66)
            if beat in (1, 3):
                add_note(ev_d, 9, 51, t_b + swing, 0.25, 48)
                add_note(ev_d, 9, 38, t_b, 0.25, 64 + rng.randint(-4, 4))
            else:
                add_note(ev_d, 9, 36, t_b, 0.3, 62 if beat == 0 else 50)
            if beat == 3 and b_idx % 4 == 3:
                add_note(ev_d, 9, 38, t_b + swing, 0.2, 52)

        # Playful original right-hand jukebox melody phrases (leave tasteful space!)
        if b_idx % 4 != 3:
            phrase_beats = [0.0, swing, 1.0, 2.0, 2.0 + swing]
            for j, pb in enumerate(phrase_beats):
                if rng.random() < 0.72:
                    if j == 0:
                        note = chord[-1] + 12 if chord[-1] < 66 else chord[-1]
                    else:
                        note = rng.choice(f_blues)
                    dur = 0.75 if j in (2, 4) else 0.45
                    add_note(ev_p, 0, note, b0 + pb, dur, 78 + rng.randint(-5, 6))
                    if b_idx >= 12 and b_idx < 20 and j in (0, 3):
                        add_note(ev_v, 2, note, b0 + pb, 1.4, 62)
        else:
            # Turnaround sparkle
            for j, note in enumerate([72, 74, 72, 69]):
                add_note(ev_p, 0, note, b0 + j * 0.5, 0.45, 74 - j * 3)

    # Extra silence marker at end so FluidSynth captures trailing reverb tail cleanly
    end_tick = int((bars * 4.0 + 6.0) * TICKS_PER_BEAT)
    ev_p.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))

    write_events(tr_piano, ev_p)
    write_events(tr_bass, ev_b)
    write_events(tr_drums, ev_d)
    write_events(tr_vibe, ev_v)
    mid.tracks.extend([tr_piano, tr_bass, tr_drums, tr_vibe])
    loop_seconds = bars * 4.0 * 60.0 / PUB_BPM
    return mid, loop_seconds


# ---------------------------------------------------------------------------
# HIGH STREET BUSKER: Bob Marrow's reggae ukulele skank (C major, 90 BPM, 20 bars = 53.33 s)
# ---------------------------------------------------------------------------
BUSKER_BPM = 90
BUSKER_BARS = 20


def build_busker_midi(bars: int = BUSKER_BARS, seed: int = 4092) -> tuple[mido.MidiFile, float]:
    """Build Bob Marrow's sunny dusk reggae ukulele with offbeat skank, dub bass & shaker."""
    rng = random.Random(seed)
    mid = mido.MidiFile(ticks_per_beat=TICKS_PER_BEAT)
    tempo = mido.bpm2tempo(BUSKER_BPM)

    # 20 bars = 8-bar A + 4-bar B + 8-bar A'
    # Ukulele high re-entrant-inspired voicings (G4-C5-E5-A5 range)
    prog = [
        ("C", 48, [67, 72, 76, 79]),
        ("C", 48, [67, 72, 76, 79]),
        ("G", 43, [67, 71, 74, 79]),
        ("G", 43, [67, 71, 74, 79]),
        ("Am", 45, [69, 72, 76, 81]),
        ("F", 41, [69, 72, 77, 81]),
        ("C", 48, [67, 72, 76, 79]),
        ("G", 43, [67, 71, 74, 79]),
        # Bridge (4 bars)
        ("F", 41, [69, 72, 77, 81]),
        ("F", 41, [69, 72, 77, 81]),
        ("C", 48, [67, 72, 76, 79]),
        ("G", 43, [67, 71, 74, 79]),
        # A' (8 bars)
        ("C", 48, [67, 72, 76, 79]),
        ("Am", 45, [69, 72, 76, 81]),
        ("F", 41, [69, 72, 77, 81]),
        ("G", 43, [67, 71, 74, 79]),
        ("C", 48, [67, 72, 76, 79]),
        ("F", 41, [69, 72, 77, 81]),
        ("C", 48, [67, 72, 76, 79]),
        ("G", 43, [67, 71, 74, 79]),
    ][:bars]

    # Track 0: Ukulele rhythm skank (GM 24 Nylon Guitar, high register)
    tr_uke = mido.MidiTrack()
    tr_uke.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    ev_u: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=0, program=24, time=0)),
        (0, mido.Message("control_change", channel=0, control=7, value=104, time=0)),
        (0, mido.Message("control_change", channel=0, control=10, value=56, time=0)),
    ]

    # Track 1: Lead ukulele picking (GM 24 Nylon Guitar, slightly panned right)
    tr_lead = mido.MidiTrack()
    ev_l: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=1, program=24, time=0)),
        (0, mido.Message("control_change", channel=1, control=7, value=94, time=0)),
        (0, mido.Message("control_change", channel=1, control=10, value=74, time=0)),
    ]

    # Track 2: Warm street bass (GM 32 Acoustic Bass)
    tr_bass = mido.MidiTrack()
    ev_b: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=2, program=32, time=0)),
        (0, mido.Message("control_change", channel=2, control=7, value=100, time=0)),
        (0, mido.Message("control_change", channel=2, control=10, value=62, time=0)),
    ]

    # Track 3: Light street percussion (shaker 70, rimshot 37, soft kick 36)
    tr_perc = mido.MidiTrack()
    ev_p: list[tuple[int, mido.Message]] = [
        (0, mido.Message("program_change", channel=9, program=0, time=0)),
        (0, mido.Message("control_change", channel=9, control=7, value=76, time=0)),
    ]

    c_pent = [72, 74, 76, 79, 81, 84]

    for b_idx, (name, root, chord) in enumerate(prog):
        b0 = b_idx * 4.0

        # Classic reggae offbeat ukulele skank on & of 1, & of 2, & of 3, & of 4!
        for off in (0.5, 1.5, 2.5, 3.5):
            vel = 86 if off in (1.5, 3.5) else 72
            for k, n in enumerate(chord):
                add_note(ev_u, 0, n, b0 + off + k * 0.012, 0.22, vel + rng.randint(-5, 4))
            # Occasional double-skank bounce on beat 3.75
            if off == 2.5 and b_idx % 2 == 1:
                for k, n in enumerate(chord[:3]):
                    add_note(ev_u, 0, n, b0 + 2.75 + k * 0.01, 0.16, 62)

        # Laid-back one-drop reggae bass (drops on beat 1 & 2.5 & 3)
        add_note(ev_b, 2, root, b0 + 0.0, 0.75, 92)
        add_note(ev_b, 2, root + 7, b0 + 2.0, 0.45, 78)
        add_note(ev_b, 2, root + (3 if "m" in name else 4), b0 + 2.5, 0.45, 82)
        add_note(ev_b, 2, root, b0 + 3.0, 0.75, 88)

        # Light one-drop percussion: soft shaker 8ths, cross-stick on beat 3, light kick on 3
        for eighth in range(8):
            add_note(ev_p, 9, 70, b0 + eighth * 0.5, 0.15, 46 if eighth % 2 == 0 else 58)
        add_note(ev_p, 9, 37, b0 + 2.0, 0.2, 68)
        add_note(ev_p, 9, 36, b0 + 2.0, 0.3, 66)
        if b_idx % 2 == 1:
            add_note(ev_p, 9, 37, b0 + 3.5, 0.15, 50)

        # Cheerful original plucked busker melody over bars 4..19
        if b_idx >= 2:
            slots = [0.0, 0.75, 1.5, 2.0, 3.0]
            for s_idx, sb in enumerate(slots):
                if rng.random() < 0.65:
                    n = chord[s_idx % len(chord)] if s_idx == 0 else rng.choice(c_pent)
                    add_note(ev_l, 1, n, b0 + sb, 0.55, 78 + rng.randint(-6, 6))

    end_tick = int((bars * 4.0 + 5.0) * TICKS_PER_BEAT)
    ev_u.append((end_tick, mido.Message("control_change", channel=0, control=123, value=0)))

    write_events(tr_uke, ev_u)
    write_events(tr_lead, ev_l)
    write_events(tr_bass, ev_b)
    write_events(tr_perc, ev_p)
    mid.tracks.extend([tr_uke, tr_lead, tr_bass, tr_perc])
    loop_seconds = bars * 4.0 * 60.0 / BUSKER_BPM
    return mid, loop_seconds
