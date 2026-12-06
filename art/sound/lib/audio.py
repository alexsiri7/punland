"""Shared deterministic synthesis, FluidSynth rendering, loop-seam wrapping, EBU R128 loudness
normalisation, bit-exact Ogg Vorbis encoding, and indie-dusk waveform preview generation.

Follows the asset contract in issues #408 and #409:
- Ogg Vorbis, 44.1 kHz, stereo for `music` and `ambience`, mono for `sfx`.
- Loudness: ~-16 LUFS for music/ambience, ~-14 LUFS for sfx; true peaks strictly below -1 dBFS.
- Budgets: music <= 1.5 MB, ambience <= 600 KB, sfx <= 60 KB.
- Seamless loops with tail-folding and boundary crossfade.
- Deterministic output (seeded PRNG + bitexact Vorbis flags).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Literal

import mido
import numpy as np
from PIL import Image, ImageDraw
from scipy import signal
from scipy.io import wavfile

SR = 44100
Kind = Literal["music", "ambience", "sfx"]

SOUNDFONT_SHA256 = "74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0"
SOUNDFONT_DEB_URL = (
    "https://deb.debian.org/debian/pool/main/f/fluid-soundfont/"
    "fluid-soundfont-gm_3.1-5.3_all.deb"
)

BUDGET_BYTES: dict[Kind, int] = {
    "music": 1_500_000,
    "ambience": 600_000,
    "sfx": 60_000,
}

TARGET_LUFS: dict[Kind, float] = {
    "music": -16.0,
    "ambience": -16.0,
    "sfx": -14.0,
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_soundfont() -> Path:
    """Locate (or download into ~/.cache/punland) FluidR3_GM.sf2 and verify its pinned SHA-256."""
    candidates: list[Path] = []
    if env := os.environ.get("PUNLAND_SOUNDFONT"):
        candidates.append(Path(env))
    candidates.extend([
        Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
        Path.home() / ".cache" / "punland" / "FluidR3_GM.sf2",
    ])
    for cand in candidates:
        if cand.is_file():
            digest = sha256_file(cand)
            if digest != SOUNDFONT_SHA256:
                raise RuntimeError(
                    f"Soundfont {cand} checksum mismatch: got {digest}, expected {SOUNDFONT_SHA256}"
                )
            return cand

    cache_dir = Path.home() / ".cache" / "punland"
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / "FluidR3_GM.sf2"
    with tempfile.TemporaryDirectory() as td:
        deb_path = Path(td) / "fluid-soundfont-gm.deb"
        urllib.request.urlretrieve(SOUNDFONT_DEB_URL, deb_path)
        subprocess.run(["dpkg-deb", "-x", str(deb_path), td], check=True)
        extracted = Path(td) / "usr" / "share" / "sounds" / "sf2" / "FluidR3_GM.sf2"
        digest = sha256_file(extracted)
        if digest != SOUNDFONT_SHA256:
            raise RuntimeError(
                f"Downloaded FluidR3_GM.sf2 checksum mismatch: {digest} != {SOUNDFONT_SHA256}"
            )
        extracted.replace(target)
    return target


def render_midi(
    mid: mido.MidiFile,
    *,
    gain: float = 0.75,
    reverb: bool = True,
    chorus: bool = False,
    reverb_room: float = 0.35,
    reverb_damp: float = 0.5,
    reverb_level: float = 0.35,
) -> np.ndarray:
    """Render a mido.MidiFile via FluidSynth to float64 stereo array (N, 2) at 44.1 kHz."""
    sf2 = ensure_soundfont()
    with tempfile.TemporaryDirectory() as td:
        midi_path = Path(td) / "score.mid"
        wav_path = Path(td) / "raw.wav"
        mid.save(str(midi_path))
        cmd = [
            "fluidsynth",
            "-ni",
            "-q",
            "-g",
            f"{gain:.3f}",
            "-r",
            str(SR),
            "-o",
            f"synth.reverb.active={'yes' if reverb else 'no'}",
            "-o",
            f"synth.reverb.room-size={reverb_room:.2f}",
            "-o",
            f"synth.reverb.damp={reverb_damp:.2f}",
            "-o",
            f"synth.reverb.level={reverb_level:.2f}",
            "-o",
            f"synth.chorus.active={'yes' if chorus else 'no'}",
            "-F",
            str(wav_path),
            str(sf2),
            str(midi_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        sr_read, data = wavfile.read(str(wav_path))
        assert sr_read == SR, f"Unexpected sample rate {sr_read}"
        if data.dtype == np.int16:
            arr = data.astype(np.float64) / 32768.0
        elif data.dtype == np.int32:
            arr = data.astype(np.float64) / 2147483648.0
        else:
            arr = data.astype(np.float64)
        if arr.ndim == 1:
            arr = np.stack([arr, arr], axis=1)
        return arr


def ensure_stereo(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        return np.stack([x, x], axis=1)
    return x


def ensure_mono(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        return 0.5 * (x[:, 0] + x[:, 1])
    return x


def lowpass(x: np.ndarray, cutoff_hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, cutoff_hz / (0.5 * SR), btype="low", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def highpass(x: np.ndarray, cutoff_hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(order, cutoff_hz / (0.5 * SR), btype="high", output="sos")
    return signal.sosfilt(sos, x, axis=0)


def bandpass(x: np.ndarray, low_hz: float, high_hz: float, order: int = 2) -> np.ndarray:
    sos = signal.butter(
        order,
        [low_hz / (0.5 * SR), high_hz / (0.5 * SR)],
        btype="band",
        output="sos",
    )
    return signal.sosfilt(sos, x, axis=0)


def pink_noise(rng: np.random.Generator, n: int) -> np.ndarray:
    """Seeded pink-ish noise via Voss-like 1/f spectral shaping (deterministic)."""
    white = rng.standard_normal(n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    scale = np.ones_like(freqs)
    nz = freqs > 20.0
    scale[nz] = 1.0 / np.sqrt(freqs[nz] / 20.0)
    scale[0] = 0.0
    pink = np.fft.irfft(spec * scale, n=n)
    peak = np.max(np.abs(pink)) or 1.0
    return pink / peak


def tape_warmth(x: np.ndarray, drive: float = 1.35, cutoff_hz: float = 8200.0) -> np.ndarray:
    """Subtle lo-fi indie-dusk tape warmth: soft saturation + gentle top rolloff."""
    y = np.tanh(x * drive) / math.tanh(drive)
    y = highpass(y, 32.0, order=2)
    y = lowpass(y, cutoff_hz, order=2)
    return y


def vinyl_crackle(rng: np.random.Generator, n: int, level: float = 0.008) -> np.ndarray:
    """Gentle warm jukebox vinyl surface warmth and occasional tiny dust pops."""
    hiss = bandpass(rng.standard_normal((n, 2)), 900.0, 5200.0, order=2) * (level * 0.35)
    # Sparse tiny pops
    pops = np.zeros((n, 2), dtype=np.float64)
    n_pops = max(1, int(n / SR * 2.2))
    idx = rng.integers(100, max(101, n - 100), size=n_pops)
    amps = rng.uniform(0.3, 1.0, size=n_pops) * level * 1.4
    signs = rng.choice([-1.0, 1.0], size=n_pops)
    for pos, a, s in zip(idx, amps, signs):
        k = np.arange(18)
        imp = s * a * np.exp(-k / 3.5) * np.cos(k * 0.9)
        pops[pos : pos + 18, 0] += imp * 0.9
        pops[pos : pos + 18, 1] += imp * 0.75
    return hiss + pops


def stereo_echo(
    x: np.ndarray,
    delay_l_s: float = 0.37,
    delay_r_s: float = 0.51,
    feedback: float = 0.38,
    wet: float = 0.32,
    damp_hz: float = 3400.0,
) -> np.ndarray:
    """Warm damped ping-pong tape echo (clean NumPy tap accumulation)."""
    st = ensure_stereo(x)
    n = len(st)
    dl = int(delay_l_s * SR)
    dr = int(delay_r_s * SR)
    wet_buf = np.zeros_like(st)
    src = lowpass(st, damp_hz, order=2)
    gain = 1.0
    for tap in range(1, 7):
        gain *= feedback
        if gain < 0.01:
            break
        off_l = (tap // 2) * (dl + dr) + (dl if tap % 2 == 1 else 0)
        off_r = (tap // 2) * (dl + dr) + (dr if tap % 2 == 1 else 0)
        if off_l < n:
            ch = 0 if tap % 2 == 1 else 1
            wet_buf[off_l:, 0] += src[: n - off_l, ch] * gain
        if off_r < n:
            ch = 1 if tap % 2 == 1 else 0
            wet_buf[off_r:, 1] += src[: n - off_r, ch] * gain
        src = lowpass(src, damp_hz * 0.92, order=1)
    return st * (1.0 - wet * 0.35) + wet_buf * wet


def make_seamless_loop(audio: np.ndarray, loop_samples: int, xfade_s: float = 0.08) -> np.ndarray:
    """Fold reverb/release tail past `loop_samples` back onto the start, then apply a subtle
    micro-crossfade across the loop seam so there is zero click when looping."""
    st = ensure_stereo(audio)
    if len(st) < loop_samples:
        pad = np.zeros((loop_samples - len(st), 2), dtype=np.float64)
        st = np.vstack([st, pad])
    out = st[:loop_samples].copy()
    tail = st[loop_samples:]
    if len(tail) > 0:
        m = min(len(tail), loop_samples)
        # Fade out the very end of tail so it never truncates sharply
        fade_len = min(m, int(0.25 * SR))
        env = np.ones(m, dtype=np.float64)
        if fade_len > 1:
            env[-fade_len:] = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_len)))
        out[:m] += tail[:m] * env[:, None]

    # Gentle cosine boundary polish over xfade_s to eliminate any sub-sample DC jump
    xf = min(int(xfade_s * SR), loop_samples // 16)
    if xf > 4:
        # Match end sample linearly toward start sample over a tiny window
        diff = out[-1] - out[0]
        ramp = np.linspace(0.0, 1.0, xf)[:, None]
        out[-xf:] -= 0.5 * diff * ramp
        out[:xf] += 0.5 * diff * (1.0 - ramp)
    return out


def measure_audio(path: Path) -> dict[str, float | int | str]:
    """Read codec, sample rate, channels, duration, size, integrated LUFS and true peak."""
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate,channels:format=duration,size",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(probe.stdout)
    stream = info["streams"][0]
    fmt = info["format"]

    ebur = subprocess.run(
        [
            "ffmpeg",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    lufs = float("nan")
    peak = float("nan")
    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.]+)\s*LUFS", ebur.stderr)
    if m_i:
        lufs = float(m_i.group(1))
    m_p = re.search(r"True peak:\s*\n\s*Peak:\s*([-\d.]+)\s*dBFS", ebur.stderr)
    if m_p:
        peak = float(m_p.group(1))

    return {
        "codec": stream["codec_name"],
        "sample_rate": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "duration": float(fmt["duration"]),
        "size": int(fmt["size"]),
        "lufs": lufs,
        "true_peak": peak,
    }


def draw_waveform_png(
    samples: np.ndarray,
    out_png: Path,
    *,
    title: str,
    kind: Kind,
    loop: bool,
    metrics: dict[str, float | int | str],
) -> None:
    """Render an indie-dusk styled waveform preview PNG (matches STYLE.md palette)."""
    w, h = 960, 300
    bg = (28, 29, 34)        # #1C1D22 Slot dark
    panel = (38, 39, 46)     # #26272E Slot
    grid = (58, 60, 70)      # #3A3C46 Slot edge
    gold = (227, 197, 138)   # #E3C58A Sign gold
    text = (232, 228, 220)   # #E8E4DC UI text
    peak_col = (95, 163, 154) if kind != "sfx" else (200, 72, 59)   # Spray teal / Poster red
    rms_col = (138, 127, 168) if kind != "sfx" else (232, 181, 102) # Poster violet / Window glow

    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    pad_x, top_y, bot_y = 28, 58, h - 42
    draw.rounded_rectangle([pad_x - 8, top_y - 8, w - pad_x + 8, bot_y + 8], radius=10, fill=panel, outline=grid)

    mid_y = (top_y + bot_y) // 2
    half_h = (bot_y - top_y) // 2 - 6
    draw.line([(pad_x, mid_y), (w - pad_x, mid_y)], fill=grid, width=1)
    for frac in (0.5, -0.5):
        gy = int(mid_y + frac * half_h)
        draw.line([(pad_x, gy), (w - pad_x, gy)], fill=(48, 50, 59), width=1)

    mono = ensure_mono(samples)
    cols = w - 2 * pad_x
    n = len(mono)
    for c in range(cols):
        i0 = int(c * n / cols)
        i1 = max(i0 + 1, int((c + 1) * n / cols))
        seg = mono[i0:i1]
        p_val = float(np.max(np.abs(seg))) if len(seg) else 0.0
        r_val = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
        px_p = int(min(1.0, p_val) * half_h)
        px_r = int(min(1.0, r_val) * half_h)
        x = pad_x + c
        if px_p > 0:
            draw.line([(x, mid_y - px_p), (x, mid_y + px_p)], fill=peak_col, width=1)
        if px_r > 0:
            draw.line([(x, mid_y - px_r), (x, mid_y + px_r)], fill=rms_col, width=1)

    loop_tag = "LOOP" if loop else "ONE-SHOT"
    clean_title = title.replace("—", "-").replace("–", "-").replace("·", "/")
    header = f"{clean_title}   [{kind.upper()} / {loop_tag}]"
    draw.text((pad_x, 18), header, fill=gold)

    dur = metrics["duration"]
    kb = metrics["size"] / 1024.0
    ch = "stereo" if metrics["channels"] == 2 else "mono"
    lufs = metrics["lufs"]
    tp = metrics["true_peak"]
    lufs_str = f"{lufs:.1f} LUFS" if not math.isnan(lufs) else "n/a LUFS"
    tp_str = f"{tp:.1f} dBFS" if not math.isnan(tp) else "n/a dBFS"
    footer = f"{dur:.2f}s  |  44.1 kHz {ch} Ogg Vorbis  |  {kb:.1f} KB  |  {lufs_str}  |  peak {tp_str}"
    draw.text((pad_x, h - 26), footer, fill=text)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_png))


def _normalize_to_wav(raw_wav: Path, norm_wav: Path, *, kind: Kind, channels: int) -> None:
    """Two-pass ffmpeg loudnorm to target LUFS & TP=-2.0 dBFS; fallback for very short SFX."""
    target_i = TARGET_LUFS[kind]
    target_tp = -2.0
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_wav),
            "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    use_two_pass = False
    if m:
        stats = json.loads(m.group(0))
        try:
            in_i = float(stats["input_i"])
            in_tp = float(stats["input_tp"])
            if math.isfinite(in_i) and in_i > -60.0 and math.isfinite(in_tp):
                use_two_pass = True
        except ValueError:
            use_two_pass = False

    if use_two_pass:
        af = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA=11:"
            f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
            f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(raw_wav),
                "-af",
                af,
                "-ar",
                str(SR),
                "-ac",
                str(channels),
                "-c:a",
                "pcm_s16le",
                str(norm_wav),
            ],
            check=True,
        )
    else:
        # Short transient SFX: RMS-target gain + soft true-peak limiter below -1.5 dBFS
        sr_r, data = wavfile.read(str(raw_wav))
        x = data.astype(np.float64) / 32768.0
        rms = float(np.sqrt(np.mean(x * x))) or 1e-6
        target_rms = 10.0 ** ((target_i + 2.0) / 20.0)
        x = x * (target_rms / rms)
        max_lin = 10.0 ** (target_tp / 20.0)
        peak = float(np.max(np.abs(x))) or 1.0
        if peak > max_lin:
            x = np.tanh(x * (1.25 / peak)) * max_lin
        pcm = np.clip(np.round(x * 32767.0), -32767, 32767).astype(np.int16)
        wavfile.write(str(norm_wav), sr_r, pcm)


def export_sound(
    audio: np.ndarray,
    out_path: str | Path,
    *,
    kind: Kind,
    loop: bool,
    title: str,
    preview_dir: str | Path | None = None,
    vorbis_quality: float = 4.0,
) -> dict[str, float | int | str]:
    """Normalise, encode deterministic Ogg Vorbis, verify contract budgets, and write preview."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    channels = 1 if kind == "sfx" else 2
    arr = ensure_mono(audio) if channels == 1 else ensure_stereo(audio)

    # Pre-scale safely to -3 dBFS peak before loudnorm so int16 intermediate never clips
    peak = float(np.max(np.abs(arr))) or 1.0
    arr = arr * (0.70 / peak)
    pcm_raw = np.clip(np.round(arr * 32767.0), -32767, 32767).astype(np.int16)

    with tempfile.TemporaryDirectory() as td:
        raw_wav = Path(td) / "raw.wav"
        norm_wav = Path(td) / "norm.wav"
        wavfile.write(str(raw_wav), SR, pcm_raw)
        _normalize_to_wav(raw_wav, norm_wav, kind=kind, channels=channels)

        # If looping, polish exact sample seam after loudnorm as well
        sr_n, norm_pcm = wavfile.read(str(norm_wav))
        norm_f = norm_pcm.astype(np.float64) / 32768.0
        if loop and len(norm_f) > 1000:
            xf = min(int(0.015 * SR), len(norm_f) // 16)
            diff = norm_f[-1] - norm_f[0]
            ramp = np.linspace(0.0, 1.0, xf)
            if norm_f.ndim == 2:
                ramp = ramp[:, None]
            norm_f[-xf:] -= 0.5 * diff * ramp
            norm_f[:xf] += 0.5 * diff * (1.0 - ramp)
            # Re-verify peak safely under -1.2 dBFS
            p_after = float(np.max(np.abs(norm_f))) or 1.0
            if p_after > 0.86:
                norm_f *= 0.86 / p_after
            norm_pcm = np.clip(np.round(norm_f * 32767.0), -32767, 32767).astype(np.int16)
            wavfile.write(str(norm_wav), sr_n, norm_pcm)

        # Encode bit-exact Ogg Vorbis; step quality down slightly only if needed for size budget
        q = vorbis_quality
        while True:
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(norm_wav),
                    "-ar",
                    str(SR),
                    "-ac",
                    str(channels),
                    "-c:a",
                    "libvorbis",
                    "-q:a",
                    f"{q:.1f}",
                    "-fflags",
                    "+bitexact",
                    "-flags:a",
                    "+bitexact",
                    "-map_metadata",
                    "-1",
                    str(out),
                ],
                check=True,
            )
            if out.stat().st_size <= BUDGET_BYTES[kind] or q <= 1.0:
                break
            q -= 0.5

        metrics = measure_audio(out)
        assert metrics["codec"] == "vorbis", f"Expected vorbis, got {metrics['codec']}"
        assert metrics["sample_rate"] == SR, f"Expected {SR} Hz, got {metrics['sample_rate']}"
        assert metrics["channels"] == channels, f"Expected {channels} ch, got {metrics['channels']}"
        assert metrics["size"] <= BUDGET_BYTES[kind], (
            f"{out} is {metrics['size']} B, exceeds {BUDGET_BYTES[kind]} B budget"
        )
        if not math.isnan(metrics["true_peak"]):
            assert metrics["true_peak"] < -1.0, (
                f"{out} true peak {metrics['true_peak']:.2f} dBFS >= -1.0 dBFS"
            )

        if preview_dir is not None:
            pdir = Path(preview_dir)
            pdir.mkdir(parents=True, exist_ok=True)
            wavfile.write(str(pdir / "preview.wav"), SR, norm_pcm)
            draw_waveform_png(
                norm_f,
                pdir / "waveform.png",
                title=title,
                kind=kind,
                loop=loop,
                metrics=metrics,
            )

    return metrics


def parse_args(description: str, default_out: str) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--out", default=default_out, help="Output .ogg file path")
    ap.add_argument("--preview", default=None, help="Directory for preview.wav and waveform.png")
    return ap.parse_args()
