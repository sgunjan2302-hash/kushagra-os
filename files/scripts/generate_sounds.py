#!/usr/bin/env python3
"""Generate the Kushagra OS Architectural Glass semantic sound theme (.oga).

Synthesizes warm, crisp, silence-trimmed stereo cues via Python wave/math and
encodes them to Ogg Vorbis (.oga) via /usr/bin/ffmpeg.
"""

from __future__ import annotations

import argparse
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Callable

SAMPLE_RATE = 48000
FFMPEG_BIN = "/usr/bin/ffmpeg"


def _clamp16(sample: float) -> int:
    val = int(round(max(-0.98, min(0.98, sample)) * 32767.0))
    return max(-32768, min(32767, val))


def _env_bell(t: float, duration: float, attack: float = 0.006, decay: float = 6.5) -> float:
    if t < 0.0 or t > duration:
        return 0.0
    att = 0.5 * (1.0 - math.cos(math.pi * min(1.0, t / max(1e-4, attack))))
    rel_window = min(0.035, duration * 0.25)
    rel = 1.0
    if t > duration - rel_window:
        rem = max(0.0, (duration - t) / max(1e-4, rel_window))
        rel = 0.5 * (1.0 - math.cos(math.pi * rem))
    return att * math.exp(-decay * t) * rel


def _tone_sample(
    freq: float,
    t: float,
    partials: tuple[tuple[float, float], ...] = ((1.0, 1.0), (2.0, 0.26), (3.0, 0.09), (4.0, 0.03)),
) -> float:
    if t < 0.0:
        return 0.0
    acc = 0.0
    for mult, amp in partials:
        acc += amp * math.sin(2.0 * math.pi * freq * mult * t)
    return acc


def _render_notes(
    duration: float,
    notes: list[tuple[float, float, float, float, float]],
    *,
    decay: float = 6.5,
    attack: float = 0.006,
    partials: tuple[tuple[float, float], ...] = ((1.0, 1.0), (2.0, 0.25), (3.0, 0.08)),
) -> list[tuple[float, float]]:
    """Render (start_s, dur_s, freq_hz, gain, pan[-1..1]) notes into stereo buffer."""
    total = int(round(duration * SAMPLE_RATE))
    buf = [[0.0, 0.0] for _ in range(total)]
    for start_s, note_dur, freq, gain, pan in notes:
        i0 = max(0, int(round(start_s * SAMPLE_RATE)))
        i1 = min(total, int(round((start_s + note_dur) * SAMPLE_RATE)))
        l_gain = gain * math.sqrt(max(0.0, 0.5 * (1.0 - pan)))
        r_gain = gain * math.sqrt(max(0.0, 0.5 * (1.0 + pan)))
        for idx in range(i0, i1):
            lt = (idx - i0) / SAMPLE_RATE
            env = _env_bell(lt, note_dur, attack=attack, decay=decay)
            sig = _tone_sample(freq, lt, partials=partials) * env
            buf[idx][0] += sig * l_gain
            buf[idx][1] += sig * r_gain
    return _normalize_and_trim(buf)


def _render_trash_empty() -> list[tuple[float, float]]:
    """Airy swept glass rustle followed by a light crystalline settle."""
    duration = 0.48
    total = int(round(duration * SAMPLE_RATE))
    buf = [[0.0, 0.0] for _ in range(total)]
    # Deterministic smooth pseudo-noise texture + gentle downward/upward glassy shimmer
    seed = 0x5A17C0DE
    lp_l = 0.0
    lp_r = 0.0
    for idx in range(total):
        t = idx / SAMPLE_RATE
        seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
        wn = ((seed / 0xFFFFFFFF) * 2.0 - 1.0)
        alpha = 0.06 + 0.14 * max(0.0, 1.0 - t / 0.30)
        lp_l = lp_l + alpha * (wn - lp_l)
        lp_r = lp_r + alpha * (-wn * 0.8 + lp_l * 0.2 - lp_r)
        swoosh_env = math.sin(math.pi * min(1.0, t / 0.30)) ** 1.4 if t < 0.30 else 0.0
        chime_t = max(0.0, t - 0.16)
        chime_env = _env_bell(chime_t, 0.30, attack=0.005, decay=9.0) if t >= 0.16 else 0.0
        chime = _tone_sample(1046.5, chime_t, ((1.0, 1.0), (2.0, 0.18))) * chime_env
        buf[idx][0] = lp_l * swoosh_env * 0.42 + chime * 0.32
        buf[idx][1] = lp_r * swoosh_env * 0.42 + chime * 0.36
    return _normalize_and_trim(buf)


def _render_volume_tick() -> list[tuple[float, float]]:
    """Crisp 78 ms rounded marimba/glass blip for volume steps."""
    return _render_notes(
        0.085,
        [(0.0, 0.080, 698.46, 0.85, -0.05), (0.004, 0.072, 1046.50, 0.28, 0.08)],
        decay=34.0,
        attack=0.002,
        partials=((1.0, 1.0), (2.0, 0.15)),
    )


def _normalize_and_trim(buf: list[list[float]], target_peak: float = 0.82) -> list[tuple[float, float]]:
    if not buf:
        return []
    peak = max(max(abs(l), abs(r)) for l, r in buf)
    if peak < 1e-6:
        return [(0.0, 0.0)]
    scale = target_peak / peak
    scaled = [(l * scale, r * scale) for l, r in buf]
    thresh = 0.0012
    start = 0
    end = len(scaled) - 1
    while start < len(scaled) and max(abs(scaled[start][0]), abs(scaled[start][1])) < thresh:
        start += 1
    while end > start and max(abs(scaled[end][0]), abs(scaled[end][1])) < thresh:
        end -= 1
    trimmed = scaled[start : end + 1]
    # Short smooth zero-crossing fade on boundaries to prevent clicks
    fade_n = min(64, len(trimmed) // 4)
    out: list[tuple[float, float]] = []
    n = len(trimmed)
    for i, (l, r) in enumerate(trimmed):
        w = 1.0
        if fade_n > 0 and i < fade_n:
            w *= i / fade_n
        if fade_n > 0 and i >= n - fade_n:
            w *= (n - 1 - i) / fade_n
        out.append((l * w, r * w))
    return out


SOUND_CUES: dict[str, Callable[[], list[tuple[float, float]]]] = {
    "desktop-login": lambda: _render_notes(
        1.10,
        [
            (0.00, 0.90, 523.25, 0.45, -0.18),  # C5
            (0.09, 0.88, 659.25, 0.48, -0.06),  # E5
            (0.18, 0.85, 783.99, 0.52, 0.08),   # G5
            (0.28, 0.80, 987.77, 0.42, 0.18),   # B5
            (0.38, 0.72, 1174.66, 0.34, 0.00),  # D6
        ],
        decay=4.4,
        attack=0.010,
    ),
    "desktop-logout": lambda: _render_notes(
        0.85,
        [
            (0.00, 0.65, 783.99, 0.48, 0.14),   # G5
            (0.12, 0.62, 587.33, 0.46, 0.00),   # D5
            (0.25, 0.58, 523.25, 0.52, -0.14),  # C5
        ],
        decay=5.2,
        attack=0.010,
    ),
    "audio-volume-change": _render_volume_tick,
    "outcome-success": lambda: _render_notes(
        0.42,
        [
            (0.00, 0.28, 698.46, 0.55, -0.12),  # F5
            (0.09, 0.32, 1046.50, 0.62, 0.12),  # C6
        ],
        decay=9.5,
        attack=0.004,
    ),
    "outcome-failure": lambda: _render_notes(
        0.46,
        [
            (0.00, 0.28, 329.63, 0.58, -0.08),  # E4
            (0.11, 0.34, 246.94, 0.65, 0.08),   # B3
        ],
        decay=8.0,
        attack=0.006,
        partials=((1.0, 1.0), (2.0, 0.18), (3.0, 0.04)),
    ),
    "device-added": lambda: _render_notes(
        0.34,
        [
            (0.00, 0.22, 659.25, 0.55, -0.15),  # E5
            (0.08, 0.25, 987.77, 0.60, 0.15),   # B5
        ],
        decay=11.0,
        attack=0.004,
    ),
    "device-removed": lambda: _render_notes(
        0.32,
        [
            (0.00, 0.20, 987.77, 0.52, 0.15),   # B5
            (0.08, 0.23, 659.25, 0.55, -0.15),  # E5
        ],
        decay=11.5,
        attack=0.004,
    ),
    "power-plug": lambda: _render_notes(
        0.36,
        [
            (0.00, 0.24, 587.33, 0.50, -0.10),  # D5
            (0.07, 0.28, 880.00, 0.58, 0.10),   # A5
            (0.07, 0.26, 1318.51, 0.24, 0.14),  # E6 shimmer
        ],
        decay=10.5,
        attack=0.004,
    ),
    "power-unplug": lambda: _render_notes(
        0.32,
        [
            (0.00, 0.20, 659.25, 0.52, 0.08),   # E5
            (0.08, 0.23, 440.00, 0.56, -0.08),  # A4
        ],
        decay=11.0,
        attack=0.005,
    ),
    "battery-caution": lambda: _render_notes(
        0.56,
        [
            (0.00, 0.22, 440.00, 0.62, -0.08),  # A4
            (0.22, 0.30, 440.00, 0.65, 0.08),   # A4
        ],
        decay=9.0,
        attack=0.005,
    ),
    "battery-low": lambda: _render_notes(
        0.74,
        [
            (0.00, 0.20, 493.88, 0.62, -0.10),  # B4
            (0.18, 0.20, 369.99, 0.64, 0.00),   # F#4
            (0.36, 0.34, 493.88, 0.66, 0.10),   # B4
        ],
        decay=8.5,
        attack=0.004,
    ),
    "trash-empty": _render_trash_empty,
    "dialog-warning-auth": lambda: _render_notes(
        0.40,
        [
            (0.00, 0.38, 523.25, 0.56, -0.08),  # C5
            (0.02, 0.36, 783.99, 0.44, 0.08),   # G5
        ],
        decay=8.5,
        attack=0.005,
    ),
}


def _write_wav(samples: list[tuple[float, float]], wav_path: Path) -> None:
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        raw = bytearray()
        for l, r in samples:
            raw.extend(struct.pack("<hh", _clamp16(l), _clamp16(r)))
        wf.writeframes(bytes(raw))


def _encode_oga(wav_path: Path, oga_path: Path, ffmpeg_bin: str) -> None:
    cmd = [
        ffmpeg_bin,
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(wav_path),
        "-af",
        "silenceremove=start_periods=1:start_threshold=-60dB:stop_periods=1:stop_threshold=-60dB",
        "-c:a",
        "libvorbis",
        "-q:a",
        "5",
        "-ar",
        str(SAMPLE_RATE),
        "-ac",
        "2",
        "-vn",
        str(oga_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not oga_path.is_file() or oga_path.stat().st_size == 0:
        raise RuntimeError(f"ffmpeg failed for {oga_path.name}: {res.stderr.strip()}")


def main(argv: list[str] | None = None) -> int:
    default_out = (
        Path(__file__).resolve().parents[1]
        / "system"
        / "usr"
        / "share"
        / "sounds"
        / "kushagra"
        / "stereo"
    )
    parser = argparse.ArgumentParser(description="Generate Kushagra OS .oga semantic sound theme cues.")
    parser.add_argument("--out", type=Path, default=default_out, help="Target stereo/ output directory")
    args = parser.parse_args(argv)

    ffmpeg_bin = FFMPEG_BIN if Path(FFMPEG_BIN).is_file() else (shutil.which("ffmpeg") or "")
    if not ffmpeg_bin:
        print("ERROR: /usr/bin/ffmpeg not found.", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        for name, synth_fn in SOUND_CUES.items():
            wav_path = tmp_dir / f"{name}.wav"
            oga_path = args.out / f"{name}.oga"
            _write_wav(synth_fn(), wav_path)
            _encode_oga(wav_path, oga_path, ffmpeg_bin)
            oga_path.chmod(0o644)
            print(f"Generated {oga_path.name} ({oga_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
