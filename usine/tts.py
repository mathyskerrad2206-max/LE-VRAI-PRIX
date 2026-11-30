"""Voix off.
  - "piper" : gratuit, local, voix française fr_FR-siwis-medium (installée par le workflow GitHub).
  - "none"  : pas de voix (texte animé + musique), utilisé si Piper est absent.
Un moteur payant pourra être ajouté ici ; il reste désactivé tant que le budget n'est pas validé.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import wave


def _model(cfg):
    return cfg.get("tts", {}).get("piper_model", "")


def available(cfg: dict) -> str:
    if cfg.get("tts", {}).get("engine") != "piper" or not os.path.exists(_model(cfg)):
        return "none"
    try:
        import piper  # noqa: F401
        return "piper"
    except ImportError:
        return "piper" if shutil.which("piper") else "none"


def wav_duration(path: str) -> float:
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def synth(text: str, out_wav: str, cfg: dict) -> str | None:
    if available(cfg) == "none":
        return None
    model = _model(cfg)
    scale = float(cfg["tts"].get("length_scale", 0.92))  # < 1 = plus rapide (rythme Shorts)
    try:  # API Python de piper-tts >= 1.3
        from piper import PiperVoice, SynthesisConfig

        voice = PiperVoice.load(model)
        with wave.open(out_wav, "wb") as wf:
            voice.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=scale))
        return out_wav
    except ImportError:
        pass
    # ancienne ligne de commande piper
    subprocess.run(["piper", "--model", model, "--length_scale", str(scale), "--output_file", out_wav],
                   input=text.encode(), check=True, capture_output=True)
    return out_wav


def caption_chunks(text: str, start: float, dur: float, max_words: int = 4):
    """Découpe la narration en blocs de quelques mots, répartis au prorata du nombre de caractères."""
    words = text.split()
    chunks = [" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words)]
    total = sum(len(c) for c in chunks) or 1
    t, out = start, []
    for c in chunks:
        d = dur * len(c) / total
        out.append((t, t + d, c))
        t += d
    return out
