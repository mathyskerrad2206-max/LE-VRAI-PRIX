"""Contrôle qualité du MP4 final. Tout échec bloque la publication."""
from __future__ import annotations

import json
import re
import subprocess

from . import render


def probe(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def mean_volume(path: str) -> float:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.search(r"mean_volume: (-?[\d.]+) dB", err)
    return float(m.group(1)) if m else -99.0


def black_ratio(path: str) -> float:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vf", "blackdetect=d=0.5:pix_th=0.05",
                          "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    return sum(float(x) for x in re.findall(r"black_duration:([\d.]+)", err))


def check(path: str, cfg: dict) -> dict:
    errors, info = [], {}
    try:
        p = probe(path)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "errors": [f"fichier illisible : {e}"], "info": {}}
    v = [s for s in p["streams"] if s["codec_type"] == "video"]
    a = [s for s in p["streams"] if s["codec_type"] == "audio"]
    dur = float(p["format"]["duration"])
    info.update(duration=round(dur, 2), size_mb=round(int(p["format"]["size"]) / 1e6, 2))
    if not v:
        errors.append("pas de piste vidéo")
    else:
        info.update(width=v[0]["width"], height=v[0]["height"], codec=v[0]["codec_name"],
                    fps=v[0]["r_frame_rate"])
        if (v[0]["width"], v[0]["height"]) != (1080, 1920):
            errors.append(f"résolution {v[0]['width']}x{v[0]['height']} ≠ 1080x1920")
    if not a:
        errors.append("pas de piste audio")
    else:
        mv = mean_volume(path)
        info["mean_volume_db"] = mv
        if mv < -40:
            errors.append(f"son quasi muet ({mv} dB)")
    lim = cfg.get("qc", {})
    if not (lim.get("min_duration", 8) <= dur <= lim.get("max_duration", 179)):
        errors.append(f"durée {dur:.1f}s hors limites")
    br = black_ratio(path)
    info["black_seconds"] = br
    if br > 1.0:
        errors.append(f"{br:.1f}s d'écran noir")
    info["min_font_px"] = render.min_font_used[0]
    if render.min_font_used[0] < render.MIN_FONT_PX:
        errors.append(f"texte trop petit ({render.min_font_used[0]} px)")
    return {"ok": not errors, "errors": errors, "info": info}


def contact_sheet(path: str, out_jpg: str, times: list[float]):
    """Planche d'images clés pour relecture humaine rapide."""
    inputs = []
    for t in times:
        inputs += ["-ss", f"{t:.2f}", "-i", path]
    n = len(times)
    filt = "".join(f"[{i}:v]scale=270:480,setsar=1[v{i}];" for i in range(n))
    filt += "".join(f"[v{i}]" for i in range(n)) + f"hstack=inputs={n}"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", filt,
                    "-frames:v", "1", "-q:v", "3", out_jpg], check=True)
    return out_jpg
