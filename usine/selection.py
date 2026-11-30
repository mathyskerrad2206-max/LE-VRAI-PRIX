"""Choix du prochain épisode + lecture des résultats du test 30 jours.

Chaque épisode porte des variables testées : catégorie, type d'accroche, tranche de durée.
On estime pour chaque variante un score (complétion moyenne + partages et abonnés pour 1 000 vues)
et on tire au sort avec Thompson sampling : les variantes prometteuses sortent plus souvent,
les autres restent testées. Aucune conclusion tant qu'une variante a moins de MIN_SAMPLES vidéos.
"""
from __future__ import annotations

import glob
import random

import yaml

MIN_SAMPLES = 4


def duration_bucket(d: float | None) -> str:
    if d is None:
        return "?"
    return "<30s" if d < 30 else ("30-45s" if d < 45 else ("45-60s" if d < 60 else "60s+"))


def load_specs(folder: str) -> list[dict]:
    out = []
    for p in sorted(glob.glob(f"{folder}/*.yaml")):
        with open(p) as f:
            s = yaml.safe_load(f)
        s["_path"] = p
        out.append(s)
    return out


def variant_scores(con) -> dict:
    """Agrège la dernière mesure de chaque vidéo publiée par variante."""
    rows = con.execute("""
      SELECT v.episode_id, v.category, v.hook_type, v.duration, s.views, s.avg_view_pct, s.shares, s.subs_gained
      FROM videos v JOIN stats s ON s.episode_id = v.episode_id
      WHERE s.id IN (SELECT MAX(id) FROM stats GROUP BY episode_id, platform)""").fetchall()
    agg: dict = {}
    for r in rows:
        views = max(r["views"] or 0, 1)
        score = (r["avg_view_pct"] or 0) / 100 + 10 * (r["shares"] or 0) / views + 20 * (r["subs_gained"] or 0) / views
        for key in (("category", r["category"]), ("hook_type", r["hook_type"]),
                    ("duration", duration_bucket(r["duration"]))):
            agg.setdefault(key, []).append(score)
    return agg


def report(con) -> list[str]:
    lines = []
    for (dim, val), sc in sorted(variant_scores(con).items()):
        mean = sum(sc) / len(sc)
        verdict = "données insuffisantes" if len(sc) < MIN_SAMPLES else f"score moyen {mean:.3f}"
        lines.append(f"{dim:9} {val:16} n={len(sc):2}  {verdict}")
    return lines or ["Aucune statistique pour l'instant."]


def pick_next(con, specs: list[dict], seed: int | None = None) -> dict | None:
    from .db import spec_hash

    published = {r[0] for r in con.execute(
        "SELECT episode_id FROM publications WHERE status IN ('published','processing','draft_sent','private_locked')")}
    blocked = {r[0]: r[1] for r in con.execute(
        "SELECT episode_id, spec_hash FROM videos WHERE status LIKE 'blocked%'")}
    todo = [s for s in specs if s["id"] not in published
            and not (s["id"] in blocked and blocked[s["id"]] == spec_hash(s))]
    if not todo:
        return None
    rng = random.Random(seed)
    agg = variant_scores(con)

    def draw(dim, val):
        sc = agg.get((dim, val), [])
        if len(sc) < MIN_SAMPLES:  # exploration : prior large
            return rng.gauss(0.5, 0.3)
        mean = sum(sc) / len(sc)
        return rng.gauss(mean, 0.15 / len(sc) ** 0.5)

    def value(s):
        return draw("category", s.get("category")) + draw("hook_type", s.get("hook_type"))

    # l'ordre du dossier sert de départage : épisodes numérotés dans l'ordre éditorial
    return max(todo, key=lambda s: (value(s) if agg else 0, -todo.index(s)))
