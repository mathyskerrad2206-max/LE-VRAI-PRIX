"""Tests des garde-fous. Lancer : python3 tests/test_pipeline.py"""
import copy
import os
import sys
import tempfile

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from usine import db, pipeline, verify  # noqa: E402

ROOT = pipeline.ROOT
SPEC = yaml.safe_load(open(os.path.join(ROOT, "episodes/001-plein-diesel.yaml")))


def test_pilot_spec_ok():
    assert verify.check_spec(SPEC).ok


def test_unsourced_number_blocks():
    s = copy.deepcopy(SPEC)
    s["scenes"][1]["title"] = "Où partent les 73 € ?"
    rep = verify.check_spec(s)
    assert not rep.ok and any("73" in e for e in rep.errors)


def test_wrong_calculation_blocks():
    s = copy.deepcopy(SPEC)
    next(f for f in s["facts"] if f["id"] == "tva")["value"] = 19.0
    assert not verify.check_spec(s).ok


def test_fact_without_source_blocks():
    s = copy.deepcopy(SPEC)
    s["facts"][0]["sources"] = []
    assert not verify.check_spec(s).ok


def test_uncertain_license_blocks():
    s = copy.deepcopy(SPEC)
    s["rights"]["assets"] = [{"url": "https://exemple.org/clip.mp4", "license": "inconnue", "proof": "x"}]
    assert not verify.check_spec(s).ok


def test_online_excerpt_check():
    pages = {u["url"]: " ".join(u["excerpts"]) for u in SPEC["sources"].values()}
    assert verify.check_spec(SPEC, online=True, fetch=lambda u: pages[u]).ok
    pages[SPEC["sources"]["dgec"]["url"]] = "autre chiffre"
    rep = verify.check_spec(SPEC, online=True, fetch=lambda u: pages[u])
    assert not rep.ok and any("introuvable" in e for e in rep.errors)


def test_html_entities_are_decoded():
    page = "<p>Un client a d&eacute;pens&eacute; en moyenne&nbsp;<b>15</b> euros, ce qui repr&#233;sente 44&#8239;%</p>"
    txt = verify.html_to_text(page)
    norm = verify.re.sub(r"\s+", " ", txt)
    assert "dépensé en moyenne 15" in norm and "ce qui représente 44" in norm


def test_one_unreachable_source_is_tolerated_if_another_confirms():
    pages = {u["url"]: " ".join(u["excerpts"]) for u in SPEC["sources"].values()}

    def fetch(u):
        if u == SPEC["sources"]["accise"]["url"]:
            raise IOError("403")
        return pages[u]
    assert verify.check_spec(SPEC, online=True, fetch=fetch).ok

    def fetch2(u):
        if u in (SPEC["sources"]["accise"]["url"], SPEC["sources"]["accise_bis"]["url"]):
            raise IOError("403")
        return pages[u]
    assert not verify.check_spec(SPEC, online=True, fetch=fetch2).ok


def test_selection_skips_published_and_unchanged_blocked():
    from usine import selection
    con = db.connect(":memory:")
    a, b = copy.deepcopy(SPEC), copy.deepcopy(SPEC)
    b["id"] = "ep002"
    assert selection.pick_next(con, [a, b])["id"] == "ep001"
    db.record_publication(con, "ep001", "youtube", "h", "v", "published")
    assert selection.pick_next(con, [a, b])["id"] == "ep002"
    db.upsert_video(con, b, None, None, None, "blocked_verify", {}, {})
    assert selection.pick_next(con, [a, b]) is None
    b["title"] = "corrigé"
    assert selection.pick_next(con, [a, b])["id"] == "ep002"


def test_duplicate_protection():
    con = db.connect(":memory:")
    assert not db.already_published(con, "youtube", "ep001", "abc")
    db.record_publication(con, "ep001", "youtube", "abc", "vid1", "published")
    assert db.already_published(con, "youtube", "ep001", "zzz")   # même épisode
    assert db.already_published(con, "youtube", "ep999", "abc")   # même fichier
    assert not db.already_published(con, "tiktok", "ep001", "abc")


def test_auto_mode_refuses_without_audit_or_access():
    cfg = pipeline.load_config()
    cfg["mode"] = "auto"
    con = db.connect(":memory:")
    with tempfile.NamedTemporaryFile(suffix=".mp4") as f:
        f.write(b"x")
        f.flush()
        ok_v = {"ok": True, "online_checked": True, "errors": [], "warnings": []}
        ok_q = {"ok": True, "errors": [], "info": {}}
        res = pipeline.stage_publish(SPEC, f.name, cfg, {}, con, ok_v, ok_q)
        assert "accès manquants" in res["youtube"] and "accès manquants" in res["tiktok"]
        secrets = {k: "x" for k in ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]}
        res = pipeline.stage_publish(SPEC, f.name, cfg, secrets, con, ok_v, ok_q)
        assert "non audité" in res["youtube"]
        bad_q = {"ok": False, "errors": ["pas de piste audio"], "info": {}}
        res = pipeline.stage_publish(SPEC, f.name, cfg, secrets, con, ok_v, bad_q)
        assert res["youtube"].startswith("BLOQUÉ")
        offline_v = dict(ok_v, online_checked=False)
        res = pipeline.stage_publish(SPEC, f.name, cfg, secrets, con, offline_v, ok_q)
        assert "non revérifiées" in res["youtube"]
    assert con.execute("SELECT COUNT(*) FROM errors").fetchone()[0] >= 4


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK ", name)
            n += 1
    print(f"{n} tests réussis")
