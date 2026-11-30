"""Bande-son originale générée par le code (aucun droit tiers) : beat lo-fi + effets aux révélations."""
from __future__ import annotations

import wave

import numpy as np

SR = 44100


def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    e = np.minimum(1, t / a) * np.exp(-t / r)
    return e


def _kick(n):
    t = np.arange(n) / SR
    f = 110 * np.exp(-t * 18) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def _hat(n, rng):
    x = rng.standard_normal(n)
    x = np.diff(x, prepend=0)  # passe-haut grossier
    return x * np.exp(-np.arange(n) / SR * 60) * 0.25


def _snare(n, rng):
    t = np.arange(n) / SR
    return (rng.standard_normal(n) * 0.5 + np.sin(2 * np.pi * 190 * t) * 0.5) * np.exp(-t * 22)


def _note(freq, n, kind="saw"):
    t = np.arange(n) / SR
    if kind == "sine":
        return np.sin(2 * np.pi * freq * t)
    # dent de scie douce (4 harmoniques)
    return sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 5))


def _lowpass(x, alpha=0.08):
    from scipy.signal import lfilter  # filtre RC simple : y += alpha * (x - y)
    return lfilter([alpha], [1, alpha - 1], x)


def render_music(duration: float, events: list[float], out_path: str, bpm: int = 100, seed: int = 7,
                 duck: list[tuple[float, float]] | None = None, music_gain: float = 1.0):
    rng = np.random.default_rng(seed)
    n = int(duration * SR) + SR
    mix = np.zeros(n)
    beat = 60 / bpm
    chords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]  # Am F C G (MIDI)
    midi = lambda m: 440 * 2 ** ((m - 69) / 12)
    nb = int(duration / beat) + 2
    for b in range(nb):
        s = int(b * beat * SR)
        if s >= n:
            break
        L = min(int(beat * SR), n - s)
        if b % 4 in (0, 2):
            mix[s:s + L] += _kick(L) * 0.9
        if b % 4 in (1, 3):
            mix[s:s + L] += _snare(L, rng) * 0.35
        for half in (0, 1):
            hs = s + int(half * beat / 2 * SR)
            hl = min(int(0.12 * SR), n - hs)
            if hl > 0:
                mix[hs:hs + hl] += _hat(hl, rng)
        if b % 4 == 0:
            ch = chords[(b // 4) % 4]
            BL = min(int(4 * beat * SR), n - s)
            pad = sum(_note(midi(m), BL) for m in ch) * 0.06
            pad *= np.minimum(1, np.arange(BL) / (0.3 * SR)) * np.minimum(1, (BL - np.arange(BL)) / (0.3 * SR))
            mix[s:s + BL] += pad
            bass = _note(midi(ch[0] - 24), BL, "sine") * 0.35 * _env(BL, 0.01, 1.2)
            mix[s:s + BL] += bass
    mix = _lowpass(mix, 0.25) * music_gain
    # effets : « tick » montant à chaque révélation
    for t in events:
        s = int(t * SR)
        L = min(int(0.25 * SR), n - s)
        if L <= 0:
            continue
        tt = np.arange(L) / SR
        blip = np.sin(2 * np.pi * (880 + 900 * tt) * tt) * np.exp(-tt * 18) * 0.35
        whoosh = rng.standard_normal(L) * np.exp(-((tt - 0.06) ** 2) / 0.002) * 0.08
        mix[s:s + L] += blip + whoosh
    if duck:  # baisse la musique sous la voix
        g = np.ones(n)
        for a, b in duck:
            g[int(a * SR):int(b * SR)] = 0.35
        mix *= _lowpass(g, 0.001)
    mix = mix[: int(duration * SR)]
    # fondu de sortie
    fo = int(0.6 * SR)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.8
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return out_path
