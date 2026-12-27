"""Offline procedural WAV SFX synthesizer & lightweight playback pool for Gacha Juice (Phase C).

Generates 7 deterministic 16-bit mono PCM WAV files under ``assets/sfx/`` (< 65 KB total)
using Python standard library only (zero external audio dependencies or network access).
"""

from __future__ import annotations

import math
import random
import struct
import time
import wave
from pathlib import Path
from typing import Callable, Optional

try:
    from core import runtime as _rt
except Exception:  # Allow pure-Python headless import without PyQt6
    _rt = None

SAMPLE_RATE = 16000
MAX_PACK_BYTES = 65_000

SFX_IDS: tuple[str, ...] = (
    "sfx_coin_insert",
    "sfx_capsule_rattle",
    "sfx_crack_tease",
    "sfx_pop_open",
    "sfx_reveal_low",
    "sfx_reveal_high",
    "sfx_new_badge",
)


def default_sfx_dir() -> Path:
    candidates = [
        Path(getattr(_rt, "BASE_DIR", ".")) / "assets" / "sfx",
        Path(__file__).resolve().parent.parent / "assets" / "sfx",
    ]
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


def _tri(phase: float) -> float:
    frac = (phase / (2.0 * math.pi)) % 1.0
    return 4.0 * abs(frac - 0.5) - 1.0


def _saw(phase: float) -> float:
    frac = (phase / (2.0 * math.pi)) % 1.0
    return 2.0 * frac - 1.0


def _adsr(t: float, dur: float, attack: float = 0.008, release: float = 0.03) -> float:
    if dur <= 0.0:
        return 0.0
    if t < attack:
        return max(0.0, t / max(1e-6, attack))
    if t > dur - release:
        return max(0.0, (dur - t) / max(1e-6, release))
    return 1.0


def _render_samples(duration_sec: float, fn: Callable[[float, int], float], gain: float = 0.55) -> list[int]:
    n = max(1, int(round(duration_sec * SAMPLE_RATE)))
    out: list[int] = []
    for i in range(n):
        t = i / float(SAMPLE_RATE)
        v = max(-1.0, min(1.0, fn(t, i) * gain))
        out.append(int(round(v * 32767.0)))
    return out


def _synth_coin_insert() -> list[int]:
    # 120ms triangle 523Hz -> 784Hz (C5 -> G5)
    dur = 0.12
    phase = 0.0

    def sample(t: float, _i: int) -> float:
        nonlocal phase
        freq = 523.25 if t < 0.055 else 783.99
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        return _tri(phase) * _adsr(t, dur, 0.004, 0.025)

    return _render_samples(dur, sample, gain=0.52)


def _synth_capsule_rattle() -> list[int]:
    # 240ms: 3 short pulses at 60ms spacing, rising 180Hz -> 240Hz
    dur = 0.24
    rng = random.Random(2401)
    phase = 0.0

    def sample(t: float, _i: int) -> float:
        nonlocal phase
        idx = int(t // 0.08)
        local = t - idx * 0.08
        if local > 0.042:
            return 0.0
        freq = 180.0 + idx * 30.0
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-local * 55.0)
        pulse = 0.72 * math.sin(phase) + 0.28 * (rng.uniform(-1.0, 1.0) * 0.45)
        return pulse * env

    return _render_samples(dur, sample, gain=0.58)


def _synth_crack_tease() -> list[int]:
    # 160ms: sawtooth downsweep 920Hz -> 280Hz + crisp crackle burst
    dur = 0.16
    rng = random.Random(2402)
    phase = 0.0

    def sample(t: float, _i: int) -> float:
        nonlocal phase
        u = t / dur
        freq = 920.0 + (280.0 - 920.0) * u
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        burst = rng.uniform(-1.0, 1.0) * math.exp(-t * 36.0) * 0.45
        return (0.65 * _saw(phase) + burst) * _adsr(t, dur, 0.003, 0.04)

    return _render_samples(dur, sample, gain=0.48)


def _synth_pop_open() -> list[int]:
    # 140ms: sine rapid rise 330Hz -> 660Hz
    dur = 0.14
    phase = 0.0

    def sample(t: float, _i: int) -> float:
        nonlocal phase
        u = min(1.0, t / 0.09)
        freq = 330.0 + 330.0 * (u * u)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        return math.sin(phase) * _adsr(t, dur, 0.004, 0.045)

    return _render_samples(dur, sample, gain=0.56)


def _synth_reveal_low() -> list[int]:
    # 260ms: triangle C5-E5-G5 warm arpeggio (Common / Uncommon)
    dur = 0.26
    notes = (523.25, 659.25, 783.99)
    step = dur / len(notes)
    phase = 0.0

    def sample(t: float, _i: int) -> float:
        nonlocal phase
        idx = min(len(notes) - 1, int(t // step))
        freq = notes[idx]
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        local = t - idx * step
        note_env = _adsr(local, step, 0.004, 0.025)
        return (0.75 * _tri(phase) + 0.25 * math.sin(phase * 2.0)) * note_env * _adsr(t, dur, 0.004, 0.05)

    return _render_samples(dur, sample, gain=0.50)


def _synth_reveal_high() -> list[int]:
    # 520ms: sine+triangle C5-E5-G5-B5-C6 bright chord + 5th shimmer (Rare / Epic / Legendary)
    dur = 0.52
    chord = (523.25, 659.25, 783.99, 987.77, 1046.50)
    shimmer = 1567.98  # G6 5th shimmer

    def sample(t: float, _i: int) -> float:
        acc = 0.0
        for idx, freq in enumerate(chord):
            onset = idx * 0.042
            if t < onset:
                continue
            dt = t - onset
            env = math.exp(-dt * 4.2) * min(1.0, dt / 0.006)
            w = 0.65 * math.sin(2.0 * math.pi * freq * dt) + 0.35 * _tri(2.0 * math.pi * freq * dt)
            acc += w * env
        if t >= 0.16:
            dt = t - 0.16
            acc += 0.32 * math.sin(2.0 * math.pi * shimmer * dt) * math.exp(-dt * 5.0)
        return (acc / 3.2) * _adsr(t, dur, 0.005, 0.08)

    return _render_samples(dur, sample, gain=0.55)


def _synth_new_badge() -> list[int]:
    # 90ms: sine sparkle 1046Hz -> 1318Hz (C6 -> E6)
    dur = 0.09
    phase = 0.0

    def sample(t: float, _i: int) -> float:
        nonlocal phase
        freq = 1046.50 if t < 0.042 else 1318.51
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        return math.sin(phase) * _adsr(t, dur, 0.003, 0.025)

    return _render_samples(dur, sample, gain=0.45)


_SYNTH_BUILDERS: dict[str, Callable[[], list[int]]] = {
    "sfx_coin_insert": _synth_coin_insert,
    "sfx_capsule_rattle": _synth_capsule_rattle,
    "sfx_crack_tease": _synth_crack_tease,
    "sfx_pop_open": _synth_pop_open,
    "sfx_reveal_low": _synth_reveal_low,
    "sfx_reveal_high": _synth_reveal_high,
    "sfx_new_badge": _synth_new_badge,
}


def _write_wav(path: Path, samples: list[int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = struct.pack(f"<{len(samples)}h", *samples)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(raw)


def generate_sfx_pack(out_dir: Optional[Path] = None, *, overwrite: bool = False) -> dict[str, Path]:
    """Ensures all 7 procedural offline WAV files exist under ``out_dir`` (< 65 KB total)."""
    target_dir = Path(out_dir) if out_dir is not None else default_sfx_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for sfx_id, builder in _SYNTH_BUILDERS.items():
        p = target_dir / f"{sfx_id}.wav"
        if overwrite or not p.exists() or p.stat().st_size < 44:
            _write_wav(p, builder())
        paths[sfx_id] = p
    return paths


def total_pack_bytes(sfx_dir: Optional[Path] = None) -> int:
    target_dir = Path(sfx_dir) if sfx_dir is not None else default_sfx_dir()
    total = 0
    for sfx_id in SFX_IDS:
        p = target_dir / f"{sfx_id}.wav"
        if p.exists():
            total += p.stat().st_size
    return total


class GachaSfxPlayer:
    """Zero-dependency offline SFX pool with cooldown (60ms), voice cap (3), and safe headless fallback."""

    def __init__(
        self,
        sfx_dir: Optional[Path] = None,
        *,
        volume: float = 0.22,
        muted: bool = False,
        cooldown_ms: int = 60,
        max_voices: int = 3,
    ) -> None:
        self._dir = Path(sfx_dir) if sfx_dir is not None else default_sfx_dir()
        self._volume = max(0.0, min(1.0, float(volume)))
        self._muted = bool(muted)
        self._cooldown_sec = max(0.0, float(cooldown_ms) / 1000.0)
        self._max_voices = max(1, int(max_voices))
        self._paths: dict[str, Path] = {}
        self._qt_effects: dict[str, object] = {}
        self._last_play_ts: dict[str, float] = {}
        self._active_order: list[str] = []
        self._backend: str = "noop"
        self.play_count: int = 0
        self.last_played_id: str = ""
        self._init_pack()

    def _init_pack(self) -> None:
        try:
            self._paths = generate_sfx_pack(self._dir, overwrite=False)
        except Exception:
            self._paths = {}
            return
        try:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtMultimedia import QSoundEffect

            for sfx_id, p in self._paths.items():
                eff = QSoundEffect()
                eff.setSource(QUrl.fromLocalFile(str(p.resolve())))
                eff.setLoopCount(1)
                eff.setVolume(self._volume)
                self._qt_effects[sfx_id] = eff
            self._backend = "qt"
            return
        except Exception:
            self._qt_effects.clear()
        try:
            import winsound  # noqa: F401

            self._backend = "winsound"
        except Exception:
            self._backend = "noop"

    @property
    def backend(self) -> str:
        return self._backend

    @property
    def muted(self) -> bool:
        return self._muted

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)

    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, float(volume)))
        for eff in self._qt_effects.values():
            try:
                eff.setVolume(self._volume)  # type: ignore[attr-defined]
            except Exception:
                pass

    def play(self, sfx_id: str, *, muted: bool = False) -> bool:
        if self._muted or muted or sfx_id not in self._paths:
            return False
        now = time.monotonic()
        if now - self._last_play_ts.get(sfx_id, -10.0) < self._cooldown_sec:
            return False
        self._last_play_ts[sfx_id] = now

        if self._backend == "qt" and sfx_id in self._qt_effects:
            try:
                while len(self._active_order) >= self._max_voices:
                    oldest = self._active_order.pop(0)
                    old_eff = self._qt_effects.get(oldest)
                    if old_eff is not None and getattr(old_eff, "isPlaying", lambda: False)():
                        old_eff.stop()  # type: ignore[attr-defined]
                eff = self._qt_effects[sfx_id]
                eff.setVolume(self._volume)  # type: ignore[attr-defined]
                eff.play()  # type: ignore[attr-defined]
                self._active_order.append(sfx_id)
                self.play_count += 1
                self.last_played_id = sfx_id
                return True
            except Exception:
                return False

        if self._backend == "winsound":
            try:
                import winsound

                winsound.PlaySound(
                    str(self._paths[sfx_id]),
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                )
                self.play_count += 1
                self.last_played_id = sfx_id
                return True
            except Exception:
                return False

        return False

    def play_reveal(self, rarity: str, *, muted: bool = False) -> bool:
        high = str(rarity or "Common") in ("Rare", "Epic", "Legendary")
        return self.play("sfx_reveal_high" if high else "sfx_reveal_low", muted=muted)

    def stop_all(self) -> None:
        for eff in self._qt_effects.values():
            try:
                eff.stop()  # type: ignore[attr-defined]
            except Exception:
                pass
        self._active_order.clear()


_SHARED_PLAYER: Optional[GachaSfxPlayer] = None


def get_gacha_sfx_player() -> GachaSfxPlayer:
    global _SHARED_PLAYER
    if _SHARED_PLAYER is None:
        _SHARED_PLAYER = GachaSfxPlayer()
    return _SHARED_PLAYER
