"""Ligne de commande.

  python -m usine run                 # produit le prochain épisode (mode défini dans config.yaml)
  python -m usine run --episode ep001 # produit un épisode précis
  python -m usine run --mode auto     # force le mode automatique (publication si accès + audits OK)
  python -m usine verify ep001        # vérifie seulement faits/sources/droits
  python -m usine report              # bilan du test 30 jours par variante
  python -m usine stats               # récupère les statistiques
  python -m usine auth-youtube        # une seule fois : obtient le refresh token YouTube
"""
import argparse
import os

from . import db, pipeline, selection, verify, youtube


def main():
    ap = argparse.ArgumentParser(prog="usine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--episode")
    r.add_argument("--mode", choices=["test", "auto"])
    r.add_argument("--online", action="store_true", help="revérifier les extraits dans les pages sources")
    v = sub.add_parser("verify")
    v.add_argument("episode")
    v.add_argument("--online", action="store_true")
    sub.add_parser("report")
    sub.add_parser("stats")
    sub.add_parser("auth-youtube")
    a = ap.parse_args()
    cfg = pipeline.load_config()
    if getattr(a, "mode", None):
        cfg["mode"] = a.mode
    if a.cmd == "run":
        pipeline.run(cfg, episode=a.episode, online=True if a.online else None)
    elif a.cmd == "verify":
        specs = selection.load_specs(os.path.join(pipeline.ROOT, cfg["paths"]["episodes"]))
        spec = next(s for s in specs if a.episode in (s["id"], s["slug"]))
        rep = verify.check_spec(spec, online=a.online).as_dict()
        print(rep)
    elif a.cmd == "report":
        con = db.connect(os.path.join(pipeline.ROOT, cfg["paths"]["db"]))
        print("\n".join(selection.report(con)))
    elif a.cmd == "stats":
        con = db.connect(os.path.join(pipeline.ROOT, cfg["paths"]["db"]))
        pipeline.stage_stats(cfg, pipeline.load_secrets(cfg), con)
    elif a.cmd == "auth-youtube":
        s = pipeline.load_secrets(cfg)
        tok = youtube.interactive_auth(s["YOUTUBE_CLIENT_ID"], s["YOUTUBE_CLIENT_SECRET"])
        print("Ajoute cette ligne dans secrets.env :\nYOUTUBE_REFRESH_TOKEN=" + tok)


if __name__ == "__main__":
    main()
