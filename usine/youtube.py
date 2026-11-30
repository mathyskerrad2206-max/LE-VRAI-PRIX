"""YouTube Data API v3 (publication) + YouTube Analytics API v2 (statistiques), via requests.

Étape unique côté utilisateur : créer un projet Google Cloud, activer les deux API, créer un
identifiant OAuth « application de bureau », lancer `python -m usine auth-youtube` une fois.
Tant que le projet n'a pas passé l'audit de conformité YouTube, les vidéos envoyées par l'API
sont verrouillées en privé : le mode auto le sait et refuse de publier (voir config.yaml).
"""
from __future__ import annotations

import http.server
import json
import os
import threading
import urllib.parse
import webbrowser

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
API = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.force-ssl",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]


def access_token(secrets: dict) -> str:
    r = requests.post(TOKEN_URL, data={
        "client_id": secrets["YOUTUBE_CLIENT_ID"], "client_secret": secrets["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": secrets["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def interactive_auth(client_id: str, client_secret: str, port: int = 8765) -> str:
    """À lancer une seule fois sur ta machine : ouvre le navigateur, renvoie le refresh token."""
    redirect = f"http://127.0.0.1:{port}/"
    code_box = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            code_box["code"] = q.get("code", [""])[0]
            self.send_response(200)
            self.end_headers()
            self.wfile.write("Autorisation reçue, tu peux fermer cet onglet.".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", port), H)
    th = threading.Thread(target=srv.handle_request, daemon=True)
    th.start()
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent"})
    print("Ouvre cette adresse si le navigateur ne s'ouvre pas :\n", url)
    webbrowser.open(url)
    th.join()
    r = requests.post(TOKEN_URL, data={"code": code_box["code"], "client_id": client_id,
                                       "client_secret": client_secret, "redirect_uri": redirect,
                                       "grant_type": "authorization_code"}, timeout=30)
    r.raise_for_status()
    return r.json()["refresh_token"]


def build_metadata(spec: dict, privacy: str, publish_at: str | None = None) -> dict:
    desc = spec["description"].strip() + "\n\n" + spec.get("pinned_comment", "").strip() + "\n\n" + " ".join(spec.get("hashtags", []))
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False,
              "containsSyntheticMedia": bool(spec.get("synthetic_media", False))}
    if publish_at:
        status.update(privacyStatus="private", publishAt=publish_at)
    title = spec["title"]
    if len(title) > 100:
        title = title[:97] + "…"
    return {"snippet": {"title": title, "description": desc[:4900], "categoryId": "27",
                        "defaultLanguage": "fr", "defaultAudioLanguage": "fr",
                        "tags": [h.lstrip("#") for h in spec.get("hashtags", [])]},
            "status": status}


def upload(path: str, metadata: dict, secrets: dict) -> str:
    tok = access_token(secrets)
    size = os.path.getsize(path)
    r = requests.post(UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status"},
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
                      data=json.dumps(metadata), timeout=60)
    r.raise_for_status()
    loc = r.headers["Location"]
    with open(path, "rb") as f:
        r2 = requests.put(loc, headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"},
                          data=f, timeout=600)
    r2.raise_for_status()
    return r2.json()["id"]


def video_status(video_id: str, secrets: dict) -> dict:
    tok = access_token(secrets)
    r = requests.get(f"{API}/videos", params={"part": "status,processingDetails", "id": video_id},
                     headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    items = r.json().get("items", [])
    return items[0] if items else {}


def stats(video_id: str, start: str, end: str, secrets: dict) -> dict:
    tok = access_token(secrets)
    r = requests.get(ANALYTICS, params={
        "ids": "channel==MINE", "startDate": start, "endDate": end, "dimensions": "video",
        "filters": f"video=={video_id}",
        "metrics": "views,averageViewPercentage,averageViewDuration,shares,likes,comments,subscribersGained"},
        headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    r.raise_for_status()
    js = r.json()
    rows = js.get("rows") or []
    if not rows:
        return {}
    names = [h["name"] for h in js["columnHeaders"]]
    return dict(zip(names, rows[0]))


def search_recent_shorts(query: str, api_key: str, published_after: str, max_results: int = 25) -> list[dict]:
    """Veille : Shorts récents les plus vus sur un mot-clé (clé API simple, gratuite dans le quota)."""
    r = requests.get(f"{API}/search", params={
        "part": "snippet", "q": query, "type": "video", "videoDuration": "short", "order": "viewCount",
        "publishedAfter": published_after, "relevanceLanguage": "fr", "regionCode": "FR",
        "maxResults": max_results, "key": api_key}, timeout=30)
    r.raise_for_status()
    ids = [it["id"]["videoId"] for it in r.json().get("items", [])]
    if not ids:
        return []
    r2 = requests.get(f"{API}/videos", params={"part": "snippet,statistics,contentDetails", "id": ",".join(ids),
                                               "key": api_key}, timeout=30)
    r2.raise_for_status()
    out = []
    for it in r2.json().get("items", []):
        out.append({"url": f"https://www.youtube.com/shorts/{it['id']}", "title": it["snippet"]["title"],
                    "channel": it["snippet"]["channelTitle"], "published_at": it["snippet"]["publishedAt"],
                    "views": int(it["statistics"].get("viewCount", 0))})
    return out
