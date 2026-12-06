# Sound & Music Licences

All audio assets in `frontend/public/sounds/` are composed and synthesized from source code under `art/sound/` with deterministic seeds (no downloaded tracks, no third-party loops, no AI-generated audio).

## Original Compositions & Synthesis
- **Author:** Punland project contributors
- **Source:** `art/sound/*.py` and `art/sound/lib/*.py`
- **Licence:** Same licence as the repository. Every melody, chord progression, rhythm pattern, and synthesized sound effect is original.

## SoundFont (Instrument Samples)
- **Name:** FluidR3_GM (`FluidR3_GM.sf2`)
- **Version:** 3.1 (Debian/Ubuntu package `fluid-soundfont-gm` `3.1-5.3`)
- **Author:** Frank Wen (Copyright © 2000–2002, 2008 Frank Wen; Debian packaging © 2008 Toby Smithe)
- **Licence:** MIT License ("I hereby release Fluid under the MIT license") — permits free commercial and non-commercial redistribution of rendered audio.
- **Pinned SHA-256:** `74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0`
- **How it is obtained:** Not committed to the repository. `art/sound/lib/audio.py` checks `PUNLAND_SOUNDFONT`, `/usr/share/sounds/sf2/FluidR3_GM.sf2` (`sudo apt-get install fluid-soundfont-gm`), or `~/.cache/punland/FluidR3_GM.sf2` (auto-downloading the pinned Debian package if missing) and verifies the exact SHA-256 checksum before rendering.

## Rendering Tools
- **FluidSynth** (LGPL-2.1) — renders MIDI sequences to PCM WAV using `FluidR3_GM.sf2`.
- **FFmpeg / libvorbis** (LGPL/BSD) — applies EBU R128 `loudnorm` and encodes deterministic 44.1 kHz Ogg Vorbis files.
