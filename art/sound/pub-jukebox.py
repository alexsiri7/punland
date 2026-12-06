#!/usr/bin/env python3
"""music/pub-jukebox — The Three Crows: warm, slightly crackly indie-dusk jukebox shuffle
with piano, upright bass, brushed drums, and subtle warm vinyl surface texture (~70 s loop).

    python3 art/sound/pub-jukebox.py \
        --out frontend/public/sounds/music/pub-jukebox.ogg \
        [--preview docs/screenshots/sound/pub-jukebox]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from lib.audio import (
    SR,
    export_sound,
    make_seamless_loop,
    parse_args,
    render_midi,
    tape_warmth,
    vinyl_crackle,
)
from lib.melody import build_pub_midi


def build(out_path: str, preview_dir: str | None) -> dict:
    mid, loop_s = build_pub_midi(seed=4091)
    raw = render_midi(mid, gain=0.72, reverb=True, reverb_room=0.38, reverb_damp=0.55, reverb_level=0.32)
    loop_samples = int(round(loop_s * SR))
    looped = make_seamless_loop(raw, loop_samples, xfade_s=0.10)
    warm = tape_warmth(looped, drive=1.45, cutoff_hz=7600.0)
    rng = np.random.default_rng(4091)
    mixed = warm + vinyl_crackle(rng, loop_samples, level=0.007)
    mixed = make_seamless_loop(mixed, loop_samples, xfade_s=0.05)
    return export_sound(
        mixed,
        out_path,
        kind="music",
        loop=True,
        title="music/pub-jukebox — The Three Crows Jukebox Shuffle",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/pub-jukebox (The Three Crows warm jukebox shuffle).",
        "frontend/public/sounds/music/pub-jukebox.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"pub-jukebox: {metrics}")
