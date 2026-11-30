"""Échantillons de voix gratuites (Piper) pour choisir la plus vivante. Lancé par .github/workflows/voix.yml."""
import os
import subprocess
import wave

from piper import PiperVoice, SynthesisConfig

TEXT = ("Cent quatre euros de diesel… et tu sais combien garde la station ? À peine un euro. Sérieux. "
        "Et là, attention : la TVA se calcule aussi sur l'accise. Six euros de taxe sur la taxe. Oui, vraiment !")
VOICES = [  # (nom, fichier, locuteur)
    ("A-siwis", "fr_FR-siwis-medium", None),
    ("B-tom", "fr_FR-tom-medium", None),
    ("C-upmc-jessica", "fr_FR-upmc-medium", 0),
    ("D-upmc-pierre", "fr_FR-upmc-medium", 1),
    ("E-gilles", "fr_FR-gilles-low", None),
]
os.makedirs("samples", exist_ok=True)
for name, model, spk in VOICES:
    path = f"models/{model}.onnx"
    if not os.path.exists(path):
        print("absent :", model)
        continue
    v = PiperVoice.load(path)
    kw = dict(length_scale=0.86, noise_scale=0.8, noise_w_scale=0.9)
    if spk is not None:
        kw["speaker_id"] = spk
    try:
        cfg = SynthesisConfig(**kw)
    except TypeError:
        kw.pop("noise_w_scale")
        cfg = SynthesisConfig(**kw)
    wav = f"samples/{name}.wav"
    with wave.open(wav, "wb") as wf:
        v.synthesize_wav(TEXT, wf, syn_config=cfg)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af", "loudnorm=I=-16",
                    "-c:a", "aac", "-b:a", "128k", f"samples/{name}.m4a"], check=True)
    os.remove(wav)
    print("ok :", name)
