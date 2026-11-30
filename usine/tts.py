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


def _google_key():
    return os.environ.get("GOOGLE_TTS_API_KEY", "")


def available(cfg: dict) -> str:
    if cfg.get("tts", {}).get("engine") == "google" and _google_key():
        return "google"
    if not os.path.exists(_model(cfg)):
        return "none"
    try:
        import piper  # noqa: F401
        return "piper"
    except ImportError:
        return "piper" if shutil.which("piper") else "none"


def wav_duration(path: str) -> float:
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def synth_google(text: str, out_wav: str, cfg: dict) -> str:
    """Google Cloud Text-to-Speech, voix Chirp 3 HD (1 M de caractères gratuits/mois ; ~30 000 utilisés/mois)."""
    import base64

    import requests

    g = cfg["tts"].get("google", {})
    body = {"input": {"text": text},
            "voice": {"languageCode": "fr-FR", "name": g.get("voice", "fr-FR-Chirp3-HD-Puck")},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 44100,
                            "speakingRate": g.get("speaking_rate", 1.08)}}
    r = requests.post("https://texttospeech.googleapis.com/v1/text:synthesize",
                      params={"key": _google_key()}, json=body, timeout=60)
    if r.status_code == 400 and "speakingRate" in r.text:  # certaines voix refusent le réglage de débit
        body["audioConfig"].pop("speakingRate")
        r = requests.post("https://texttospeech.googleapis.com/v1/text:synthesize",
                          params={"key": _google_key()}, json=body, timeout=60)
    r.raise_for_status()
    with open(out_wav, "wb") as f:
        f.write(base64.b64decode(r.json()["audioContent"]))  # LINEAR16 = WAV avec en-tête
    return out_wav


def synth(text: str, out_wav: str, cfg: dict) -> str | None:
    eng = available(cfg)
    if eng == "none":
        return None
    if eng == "google":
        try:
            return synth_google(text, out_wav, cfg)
        except Exception as e:  # noqa: BLE001  — repli automatique sur Piper
            print(f"voix Google indisponible ({e}) → repli sur Piper", flush=True)
            if not os.path.exists(_model(cfg)):
                return None
    model = _model(cfg)
    scale = float(cfg["tts"].get("length_scale", 0.92))  # < 1 = plus rapide (rythme Shorts)
    try:  # API Python de piper-tts >= 1.3
        from piper import PiperVoice, SynthesisConfig

        voice = PiperVoice.load(model)
        kw = dict(length_scale=scale, noise_scale=float(cfg["tts"].get("noise_scale", 0.8)),
                  noise_w_scale=float(cfg["tts"].get("noise_w_scale", 0.9)))
        try:
            syn = SynthesisConfig(**kw)
        except TypeError:  # anciennes versions sans noise_w_scale
            kw.pop("noise_w_scale")
            syn = SynthesisConfig(**kw)
        with wave.open(out_wav, "wb") as wf:
            voice.synthesize_wav(text, wf, syn_config=syn)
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
