"""Vérification des faits, des sources et des droits avant montage et avant publication.

Règles bloquantes :
  1. chaque fait non dérivé cite au moins une source déclarée ;
  2. chaque fait dérivé est recalculé et doit correspondre à la valeur affichée ;
  3. les contrôles de somme passent ;
  4. chaque nombre affiché à l'écran correspond à un fait ou à une constante déclarée ;
  5. chaque extrait cité est retrouvé dans la page source (mode en ligne) ;
  6. tout média externe a une licence couvrant modification + redistribution + usage commercial.
"""
from __future__ import annotations

import html
import re
import subprocess
import tempfile

OK_LICENSES = {"CC0", "CC-BY-4.0", "CC-BY-SA-4.0", "Licence-Ouverte-2.0", "propre", "procedural",
               "domaine-public"}


class Report:
    def __init__(self):
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.online_checked = False

    @property
    def ok(self):
        return not self.errors

    def as_dict(self):
        return {"ok": self.ok, "errors": self.errors, "warnings": self.warnings,
                "online_checked": self.online_checked}


def _eval(expr: str, env: dict) -> float:
    if not re.fullmatch(r"[\w\s\.\+\-\*/\(\)]+", expr):
        raise ValueError(f"expression refusée : {expr}")
    return float(eval(expr, {"__builtins__": {}}, env))  # noqa: S307 (expression filtrée)


NUM_RE = re.compile(r"(?<![\w,.])(\d+(?:[ \u202f]\d{3})*(?:[.,]\d+)?)")


def numbers_in(text: str) -> list[float]:
    out = []
    for m in NUM_RE.findall(text):
        out.append(float(m.replace(" ", "").replace(" ", "").replace(",", ".")))
    return out


def screen_texts(spec: dict) -> list[str]:
    texts = [spec.get("title", ""), spec.get("total_label", ""), spec.get("summary_title", "")]
    for sc in spec["scenes"]:
        for k in ("title", "subtitle", "note", "question", "next", "source"):
            if sc.get(k):
                texts.append(sc[k])
        for ln in sc.get("lines", []):
            if "text" in ln:
                texts.append(ln["text"])
        for r in sc.get("rows", []):
            texts += [r.get("label", ""), r.get("value", ""), r.get("sub", "")]
    return texts


def check_spec(spec: dict, online: bool = False, fetch=None) -> Report:
    rep = Report()
    sources = spec.get("sources", {})
    env, values = {}, {}
    for f in spec.get("facts", []):
        if "derived" not in f:
            if not f.get("sources"):
                rep.errors.append(f"fait '{f['id']}' sans source")
            env[f["id"]] = f["value"]
        for s in f.get("sources", []):
            if s not in sources:
                rep.errors.append(f"fait '{f['id']}' : source inconnue '{s}'")
        values[f["id"]] = f["value"]
    for f in spec.get("facts", []):
        if "derived" in f:
            try:
                v = _eval(f["derived"], env)
            except Exception as e:  # noqa: BLE001
                rep.errors.append(f"fait '{f['id']}' : calcul impossible ({e})")
                continue
            tol = 0.5 if f.get("unit") == "%" else 0.006 + abs(v) * 1e-4
            if abs(v - f["value"]) > tol:
                rep.errors.append(f"fait '{f['id']}' : affiché {f['value']} mais calcul = {v:.4f}")
            env[f["id"]] = f["value"]
    for c in spec.get("checks", []):
        s = sum(values[p] for p in c["parts"])
        if abs(s - values[c["total"]]) > c.get("tolerance", 0.01):
            rep.errors.append(f"contrôle '{c['name']}' : {s:.2f} ≠ {values[c['total']]}")
    allowed = set(values.values()) | set(spec.get("constants", []))
    allowed |= {round(v / 100, 3) for v in values.values()}  # c€ ↔ €
    for txt in screen_texts(spec):
        for n in numbers_in(txt):
            if not any(abs(n - a) < 1e-6 for a in allowed):
                rep.errors.append(f"nombre affiché non sourcé : {n} (dans « {txt.strip()[:60]} »)")
    # droits
    for a in spec.get("rights", {}).get("assets", []):
        lic = a.get("license")
        if lic not in OK_LICENSES:
            rep.errors.append(f"média '{a.get('url')}' : licence '{lic}' non couverte → produire nos visuels")
        for k in ("url", "proof"):
            if not a.get(k):
                rep.errors.append(f"média sans {k} : {a}")
    # extraits en ligne : une page injoignable n'est bloquante que si un fait n'a plus aucune source confirmée
    if online:
        rep.online_checked = True
        confirmed = set()
        for sid, s in sources.items():
            try:
                txt = (fetch or fetch_text)(s["url"])
            except Exception as e:  # noqa: BLE001
                rep.warnings.append(f"source '{sid}' injoignable : {e}")
                continue
            norm = re.sub(r"\s+", " ", txt)
            missing = [ex for ex in s.get("excerpts", []) if re.sub(r"\s+", " ", ex) not in norm]
            for ex in missing:
                rep.errors.append(f"source '{sid}' : extrait « {ex} » introuvable dans la page")
            if not missing:
                confirmed.add(sid)
        for f in spec.get("facts", []):
            if f.get("sources") and not set(f["sources"]) & confirmed:
                rep.errors.append(f"fait '{f['id']}' : aucune source confirmée en ligne")
    else:
        rep.warnings.append("sources non revérifiées en ligne (mode hors ligne) — publication auto bloquée")
    return rep


def fetch_text(url: str) -> str:
    import requests

    r = requests.get(url, timeout=30, headers={"User-Agent": "LeVraiPrix-verifier/1.0"})
    r.raise_for_status()
    if url.lower().endswith(".pdf") or r.headers.get("content-type", "").startswith("application/pdf"):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(r.content)
            f.flush()
            return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
    return html_to_text(r.text)


def html_to_text(page: str) -> str:
    """Texte tel qu'affiché : balises retirées puis entités décodées (&eacute; → é, &nbsp; → espace insécable,
    &#8217; → ’). Sans ce décodage, un extrait accentué copié depuis la page n'était pas retrouvé (ép. 19, Arcep)."""
    return html.unescape(re.sub(r"<[^>]+>", " ", page))
