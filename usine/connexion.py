"""Connexion des comptes depuis GitHub, sans rien installer chez toi.

Étape 1 (sans code)  : affiche le lien d'autorisation à ouvrir.
Étape 2 (avec code)  : échange le code contre un jeton longue durée, écrit dans un fichier
                       temporaire que le workflow range aussitôt dans les secrets GitHub.
Rien de secret n'est affiché dans les journaux (publics sur un dépôt public).
"""
from __future__ import annotations

import os
import sys
import urllib.parse

import requests

from . import youtube


def redirect_uri() -> str:
    url = os.environ.get("PAGES_URL")
    if not url:
        import yaml
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        url = yaml.safe_load(open(os.path.join(root, "config.yaml")))["pages_url"]
    return url.rstrip("/") + "/callback.html"


def youtube_link():
    q = {"client_id": os.environ["YOUTUBE_CLIENT_ID"], "redirect_uri": redirect_uri(), "response_type": "code",
         "scope": " ".join(youtube.SCOPES), "access_type": "offline", "prompt": "consent", "state": "youtube"}
    return youtube.AUTH_URL + "?" + urllib.parse.urlencode(q)


def youtube_exchange(code: str) -> str:
    r = requests.post(youtube.TOKEN_URL, data={
        "code": code, "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"], "redirect_uri": redirect_uri(),
        "grant_type": "authorization_code"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"Échec YouTube : {r.json().get('error')} — refais l'étape 1 (le code expire vite).")
    return r.json()["refresh_token"]


TIKTOK_SCOPES = "user.info.basic,video.upload,video.publish,video.list"


def tiktok_link():
    q = {"client_key": os.environ["TIKTOK_CLIENT_KEY"], "scope": TIKTOK_SCOPES, "response_type": "code",
         "redirect_uri": redirect_uri(), "state": "tiktok"}
    return "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(q)


def tiktok_exchange(code: str) -> str:
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
        "code": urllib.parse.unquote(code), "grant_type": "authorization_code", "redirect_uri": redirect_uri()},
        headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    js = r.json()
    if "refresh_token" not in js:
        sys.exit(f"Échec TikTok : {js.get('error')} {js.get('error_description', '')}")
    return js["refresh_token"]


def main():
    platform, code = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "").strip()
    if not code:
        link = youtube_link() if platform == "youtube" else tiktok_link()
        print("\n=== ÉTAPE 1 : ouvre ce lien, accepte, puis copie le code affiché ===\n")
        print(link)
        print("\n=== ÉTAPE 2 : relance ce workflow en collant le code ===")
        return
    tok = youtube_exchange(code) if platform == "youtube" else tiktok_exchange(code)
    with open(os.environ.get("TOKEN_OUT", "/tmp/new_token"), "w") as f:
        f.write(tok)
    print(f"Connexion {platform} réussie. Jeton rangé dans les secrets du dépôt.")


if __name__ == "__main__":
    main()
