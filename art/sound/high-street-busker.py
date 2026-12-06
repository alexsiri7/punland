#!/usr/bin/env python3
"""music/high-street-busker — Bob Marrow's sunny-dusk reggae ukulele with light offbeat
skank, warm upright bass, and street shaker groove (~53.3 s loop).

    python3 art/sound/high-street-busker.py \
        --out frontend/public/sounds/music/high-street-busker.ogg \
        [--preview docs/screenshots/sound/high-street-busker]
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lib.audio import (
    SR,
    export_sound,
    make_seamless_loop,
    parse_args,
    render_midi,
    stereo_echo,
    tape_warmth,
)
from lib.melody import build_busker_midi


def build(out_path: str, preview_dir: str | None) -> dict:
    mid, loop_s = build_busker_midi(seed=4092)
    raw = render_midi(mid, gain=0.76, reverb=True, reverb_room=0.30, reverb_damp=0.45, reverb_level=0.28)
    # Subtle warm street dub-slap echo before seamless tail folding
    dub = stereo_echo(raw, delay_l_s=0.333, delay_r_s=0.500, feedback=0.22, wet=0.18, damp_hz=3200.0)
    loop_samples = int(round(loop_s * SR))
    looped = make_seamless_loop(dub, loop_samples, xfade_s=0.10)
    warm = tape_warmth(looped, drive=1.22, cutoff_hz=8800.0)
    return export_sound(
        warm,
        out_path,
        kind="music",
        loop=True,
        title="music/high-street-busker — Bob Marrow's Reggae Ukulele",
        preview_dir=preview_dir,
    )


if __name__ == "__main__":
    args = parse_args(
        "Render music/high-street-busker (Bob Marrow's reggae ukulele).",
        "frontend/public/sounds/music/high-street-busker.ogg",
    )
    metrics = build(args.out, args.preview)
    print(f"high-street-busker: {metrics}")
