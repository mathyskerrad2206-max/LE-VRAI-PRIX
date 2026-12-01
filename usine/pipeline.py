"""Chaîne complète : veille → sélection → vérification → script/voix → visuels → montage → QC → publication → stats."""
from __future__ import annotations

import json
import os
import shutil
import wave
from datetime import datetime, timedelta, timezone

import numpy as np
import yaml

from . import db, music, qc, render, selection, tts, verify, youtube, tiktok

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_config(path=None) -> dict:
    with open(path or os.path.join(ROOT, "config.yaml")) as f:
        return yaml.safe_load(f)


def load_secrets(cfg) -> dict:
    """Lit secrets.env (KEY=valeur) puis l'environnement. Jamais versionné."""
    s = {}
    p = os.path.join(ROOT, cfg.get("secrets_file", "secrets.env"))
    if os.path.exists(p):
        for line in open(p):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                s[k.strip()] = v.strip()
    for k, v in os.environ.items():
        if k.startswith(("YOUTUBE_", "TIKTOK_", "ANTHROPIC_")):
            s[k] = v
    return {k: v for k, v in s.items() if v}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


# ------------------------------------------------------------------ étapes

def stage_veille(cfg, secrets, con):
    key = secrets.get("YOUTUBE_API_KEY")
    if not key:
        log("veille : pas de YOUTUBE_API_KEY → on utilise la liste d'épisodes préparés")
        return 0
    after = (datetime.now(timezone.utc) - timedelta(days=cfg["veille"]["days"])).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = 0
    for q in cfg["veille"]["queries"]:
        try:
            for it in youtube.search_recent_shorts(q, key, after):
                con.execute("INSERT OR REPLACE INTO inspirations VALUES(?,?,?,?,?,?,?,?)",
                            (it["url"], "youtube", it["title"], it["channel"], it["views"],
                             it["published_at"], db.now(), f"requête: {q}"))
                n += 1
        except Exception as e:  # noqa: BLE001
            db.log_error(con, None, "veille", e)
    con.commit()
    log(f"veille : {n} Shorts récents enregistrés dans la table inspirations")
    return n


def build_audio_and_timing(spec, cfg, work):
    """Calcule la durée des scènes (voix off si dispo) et prépare les sous-titres."""
    engine = tts.available(cfg) if spec.get("voice", True) else "none"
    durs, voice_clips, captions = [], [], []
    for i, sc in enumerate(spec["scenes"]):
        d = sc["duration"]
        clip = None
        if engine != "none" and sc.get("narration"):
            clip = tts.synth(sc["narration"], os.path.join(work, f"voice_{i:02d}.wav"), cfg)
            d = max(d, tts.wav_duration(clip) + 0.35)
        durs.append(d)
        voice_clips.append(clip)
        captions.append(tts.caption_chunks(sc["narration"], 0.1, d - 0.35) if clip else None)
    # TikTok ne rémunère que les vidéos de plus d'une minute : on allonge les scènes si besoin
    target = cfg.get("format", {}).get("min_seconds", 0)
    if sum(durs) < target:
        k = target / sum(durs)
        durs = [d * k for d in durs]
        captions = [[(a * k, b * k, t) for a, b, t in c] if c else None for c in captions]
    return engine, durs, voice_clips, captions


def mix_audio(spec, durs, voice_clips, work):
    total = sum(durs)
    starts = np.cumsum([0] + durs[:-1]).tolist()
    events = list(starts)
    for ln in spec["scenes"][0].get("lines", []):
        if ln["t"] > 0:
            events.append(ln["t"])
    duck = [(s, s + d) for s, d, c in zip(starts, durs, voice_clips) if c]
    mpath = music.render_music(total, events, os.path.join(work, "music.wav"), duck=duck or None,
                               music_gain=0.5 if duck else 1.0)
    out = os.path.join(work, "mix.wav")
    if not duck:
        shutil.copy(mpath, out)
        return out, starts
    with wave.open(mpath) as w:
        sr = w.getframerate()
        m = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767 * 0.45
    for s, c in zip(starts, voice_clips):
        if not c:
            continue
        with wave.open(c) as w:
            v = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32767
            vsr = w.getframerate()
        if vsr != sr:  # rééchantillonnage linéaire simple
            v = np.interp(np.linspace(0, len(v), int(len(v) * sr / vsr)), np.arange(len(v)), v)
        a = int((s + 0.1) * sr)
        b = min(len(m), a + len(v))
        m[a:b] += v[: b - a]
    m = m / max(1e-6, np.abs(m).max()) * 0.9
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((m * 32767).astype(np.int16).tobytes())
    return out, starts


def stage_render(spec, cfg, out_dir):
    work = os.path.join(out_dir, "work", spec["id"])
    os.makedirs(work, exist_ok=True)
    engine, durs, clips, caps = build_audio_and_timing(spec, cfg, work)
    log(f"voix off : {engine}  |  durée prévue {sum(durs):.1f}s")
    facts = {f["id"]: f["value"] for f in spec["facts"]}
    files, t0 = [], 0.0
    for i, (sc, d, cap) in enumerate(zip(spec["scenes"], durs, caps)):
        ctx = render.Ctx(spec=spec, facts=facts, total_dur=sum(durs), t0=t0)
        p = os.path.join(work, f"scene_{i:02d}.mp4")
        render.encode_scene(sc, d, ctx, p, cap)
        files.append(p)
        t0 += d
        log(f"scène {i + 1}/{len(spec['scenes'])} ({sc['type']}) encodée")
    audio, _ = mix_audio(spec, durs, clips, work)
    norm = os.path.join(work, "mix_norm.wav")
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", audio, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                    "-ar", "44100", norm], check=True)
    final = os.path.join(out_dir, f"{spec['id']}-{spec['slug']}.mp4")
    render.concat_and_mux(files, norm, final, work)
    return final, sum(durs), engine


def publish_gate(cfg, verify_rep, qc_rep, spec) -> list[str]:
    reasons = []
    if not verify_rep["ok"]:
        reasons.append("vérification des faits/droits en échec")
    if cfg["mode"] == "auto" and not verify_rep["online_checked"]:
        reasons.append("sources non revérifiées en ligne")
    if not qc_rep["ok"]:
        reasons.append("contrôle qualité en échec")
    if spec.get("rights", {}).get("assets"):
        for a in spec["rights"]["assets"]:
            if not a.get("proof"):
                reasons.append(f"preuve de droits manquante : {a.get('url')}")
    return reasons


def cadence_ok(con, platform, cfg) -> bool:
    per_day = cfg["publication"]["per_day"]
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    n = con.execute("SELECT COUNT(*) FROM publications WHERE platform=? AND created_at>? AND status!='dry_run'",
                    (platform, since)).fetchone()[0]
    # écart minimal entre deux publications : permet des lancements de secours sans doublon de créneau
    gap = cfg["publication"].get("min_gap_hours", 0)
    recent = con.execute("SELECT COUNT(*) FROM publications WHERE platform=? AND created_at>? AND status!='dry_run'",
                         (platform, (datetime.now(timezone.utc) - timedelta(hours=gap)).isoformat())).fetchone()[0]
    return n < per_day and recent == 0


def stage_publish(spec, path, cfg, secrets, con, verify_rep, qc_rep):
    digest = db.sha256(path)
    results = {}
    blockers = publish_gate(cfg, verify_rep, qc_rep, spec)
    for platform, pc in cfg["platforms"].items():
        if not pc.get("enabled"):
            continue
        if db.already_published(con, platform, spec["id"], digest):
            results[platform] = "déjà publié → ignoré (anti-doublon)"
            continue
        if cfg["mode"] != "auto":
            payload = os.path.join(os.path.dirname(path), f"{spec['id']}-{platform}-payload.json")
            meta = youtube.build_metadata(spec, pc.get("privacy", "public")) if platform == "youtube" else \
                {"caption": spec["title"] + " " + " ".join(spec.get("hashtags", [])), "mode": pc.get("mode")}
            json.dump({"would_publish": not blockers, "blockers": blockers, "metadata": meta},
                      open(payload, "w"), ensure_ascii=False, indent=2)
            db.record_publication(con, spec["id"], platform, digest, None, "dry_run")
            results[platform] = f"mode test : rien publié, charge utile écrite dans {os.path.basename(payload)}"
            continue
        if blockers:
            results[platform] = "BLOQUÉ : " + "; ".join(blockers)
            db.log_error(con, spec["id"], f"publish:{platform}", results[platform])
            continue
        if not cadence_ok(con, platform, cfg):
            results[platform] = "quota du jour atteint → reporté"
            continue
        try:
            if platform == "youtube":
                need = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
                missing = [k for k in need if k not in secrets]
                if missing:
                    raise RuntimeError(f"accès manquants : {missing}")
                if not pc.get("api_project_audited"):
                    raise RuntimeError("projet API non audité : YouTube verrouillerait la vidéo en privé "
                                       "(non réversible). Passe l'audit puis mets api_project_audited: true.")
                vid = youtube.upload(path, youtube.build_metadata(spec, pc.get("privacy", "public")), secrets)
                db.record_publication(con, spec["id"], platform, digest, vid, "published")
                results[platform] = f"publié : https://youtube.com/shorts/{vid}"
            elif platform == "tiktok":
                need = ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"]
                missing = [k for k in need if k not in secrets]
                if missing:
                    raise RuntimeError(f"accès manquants : {missing}")
                mode = pc.get("mode", "draft")
                if mode == "direct" and not pc.get("app_audited"):
                    raise RuntimeError("appli TikTok non auditée : publication directe forcée en privé. "
                                       "Utilise mode: draft ou passe l'audit.")
                cap = spec["title"] + " " + " ".join(spec.get("hashtags", []))
                pid = tiktok.post(path, cap, secrets, mode=mode, audited=pc.get("app_audited", False))
                st = "draft_sent" if mode == "draft" else "processing"
                db.record_publication(con, spec["id"], platform, digest, pid, st)
                results[platform] = f"{st} (publish_id {pid})"
        except Exception as e:  # noqa: BLE001
            results[platform] = f"ERREUR : {e}"
            db.log_error(con, spec["id"], f"publish:{platform}", e)
    return results


def stage_stats(cfg, secrets, con):
    rows = con.execute("SELECT episode_id, platform, remote_id, created_at FROM publications "
                       "WHERE status='published' AND remote_id IS NOT NULL").fetchall()
    n = 0
    today = datetime.now(timezone.utc).date().isoformat()
    for r in rows:
        try:
            if r["platform"] == "youtube":
                s = youtube.stats(r["remote_id"], r["created_at"][:10], today, secrets)
                if s:
                    con.execute("""INSERT INTO stats(episode_id, platform, fetched_at, views, avg_view_pct,
                      avg_view_s, shares, likes, comments, subs_gained, raw_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                                (r["episode_id"], "youtube", db.now(), s.get("views"), s.get("averageViewPercentage"),
                                 s.get("averageViewDuration"), s.get("shares"), s.get("likes"), s.get("comments"),
                                 s.get("subscribersGained"), json.dumps(s)))
                    n += 1
        except Exception as e:  # noqa: BLE001
            db.log_error(con, r["episode_id"], "stats", e)
    con.commit()
    log(f"statistiques : {n} vidéo(s) mises à jour")
    return n


def run(cfg, episode=None, online=None, publish=True):
    secrets = load_secrets(cfg)
    out_dir = os.path.join(ROOT, cfg["paths"]["output"])
    os.makedirs(out_dir, exist_ok=True)
    con = db.connect(os.path.join(ROOT, cfg["paths"]["db"]))
    log(f"mode : {cfg['mode']}")
    stage_veille(cfg, secrets, con)
    specs = selection.load_specs(os.path.join(ROOT, cfg["paths"]["episodes"]))
    if episode:
        spec = next((s for s in specs if s["id"] == episode or s["slug"] == episode), None)
    else:
        spec = selection.pick_next(con, specs)
    if not spec:
        log("aucun épisode prêt : ajoute une fiche dans episodes/ (voir backlog.yaml)")
        return None
    log(f"épisode choisi : {spec['id']} — {spec['title']}")
    if online is None:
        online = cfg["mode"] == "auto"
    vrep = verify.check_spec(spec, online=online).as_dict()
    for e in vrep["errors"]:
        log(f"  ✗ {e}")
    for w in vrep["warnings"]:
        log(f"  ! {w}")
    if not vrep["ok"]:
        db.log_error(con, spec["id"], "verify", vrep["errors"])
        db.upsert_video(con, spec, None, None, None, "blocked_verify", vrep, {})
        log("arrêt : faits ou droits non conformes → pas de montage")
        return {"spec": spec, "verify": vrep}
    log("vérification des faits : OK")
    try:
        path, dur, engine = stage_render(spec, cfg, out_dir)
    except Exception as e:  # noqa: BLE001
        db.log_error(con, spec["id"], "render", e)
        raise
    qrep = qc.check(path, cfg)
    qrep["info"]["voice_engine"] = engine
    sheet = qc.contact_sheet(path, path[:-4] + "-planche.jpg",
                             [0.4] + [dur * k for k in (0.12, 0.25, 0.37, 0.5, 0.6, 0.72, 0.82)] + [dur - 1.5])
    log(f"contrôle qualité : {'OK' if qrep['ok'] else 'ÉCHEC'} {qrep['info']}")
    for e in qrep["errors"]:
        log(f"  ✗ {e}")
    digest = db.sha256(path)
    db.upsert_video(con, spec, path, digest, dur, "qc_ok" if qrep["ok"] else "blocked_qc", vrep, qrep)
    pub = stage_publish(spec, path, cfg, secrets, con, vrep, qrep) if publish else {}
    for k, v in pub.items():
        log(f"publication {k} : {v}")
    stage_stats(cfg, secrets, con)
    return {"spec": spec, "path": path, "sheet": sheet, "verify": vrep, "qc": qrep, "publish": pub}
