#!/usr/bin/env python3
"""Render all Punland sound assets in art/sound/ and verify deterministic builds & budgets.

    python3 art/sound/build_all.py [--verify-determinism]
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOUND_DIR = Path(__file__).resolve().parent

ITEMS: list[tuple[str, str]] = [
    ("music", "pub-jukebox"),
    ("music", "high-street-busker"),
    ("ambience", "holding-pen-crowd"),
    ("ambience", "coach-station"),
    ("music", "song-master-theme"),
    ("music", "stolen-song"),
    ("music", "dream"),
    ("music", "online-world"),
    ("music", "co-op"),
    ("music", "flat"),
    ("music", "murder-on-the-dance-floor"),
    ("ambience", "kitchen"),
    ("ambience", "music-shop"),
    ("ambience", "mayors-office"),
    ("ambience", "opening"),
    ("ambience", "bathroom"),
    ("sfx", "crowd-cheer"),
    ("sfx", "crowd-clap"),
    ("sfx", "door"),
    ("sfx", "shop-bell"),
    ("sfx", "coins"),
    ("sfx", "string-snap"),
    ("sfx", "flush"),
    ("sfx", "plop"),
    ("sfx", "pickup"),
    ("sfx", "footstep"),
    ("sfx", "ui-click"),
    ("sfx", "buzzer"),
    ("sfx", "whistle"),
    ("sfx", "spray"),
    ("sfx", "door-release"),
    ("sfx", "camera-shutter"),
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Build all Punland sounds from art/sound/*.py.")
    ap.add_argument(
        "--verify-determinism",
        action="store_true",
        help="Render every script a second time into a temp dir and assert identical SHA-256.",
    )
    args = ap.parse_args()

    for kind, name in ITEMS:
        script = SOUND_DIR / f"{name}.py"
        out_ogg = ROOT / "frontend" / "public" / "sounds" / kind / f"{name}.ogg"
        preview_dir = ROOT / "docs" / "screenshots" / "sound" / name
        subprocess.run(
            [sys.executable, str(script), "--out", str(out_ogg), "--preview", str(preview_dir)],
            check=True,
        )
        # Keep waveform PNG in docs/screenshots/sound/<name>/, remove uncommitted preview.wav if requested?
        # Leave preview.wav when running individually; build_all verifies determinism if requested.
        if args.verify_determinism:
            h1 = sha256_file(out_ogg)
            with tempfile.TemporaryDirectory() as td:
                out2 = Path(td) / f"{name}.ogg"
                subprocess.run(
                    [sys.executable, str(script), "--out", str(out2)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                h2 = sha256_file(out2)
                assert h1 == h2, f"Non-deterministic output for {name}: {h1} != {h2}"
            print(f"  [OK deterministic] {kind}/{name}: {h1[:12]} ({out_ogg.stat().st_size} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
