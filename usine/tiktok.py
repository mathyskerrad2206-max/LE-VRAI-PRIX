"""TikTok Content Posting API (v2), via requests.

Deux modes :
  - "draft"  : envoi dans la boîte de réception TikTok de l'utilisateur, qui valide la publication
               dans l'appli (2 taps). Utile tant que l'appli n'est pas auditée.
  - "direct" : publication directe. Sans audit TikTok, les contenus sont forcés en « privé » (SELF_ONLY)
               et le compte doit être privé : le pipeline refuse donc le mode direct public sans audit.
"""
from __future__ import annotations

import math
import os

import requests

BASE = "https://open.tiktokapis.com/v2"
TOKEN_URL = BASE + "/oauth/token/"


def refresh(secrets: dict) -> str:
    r = requests.post(TOKEN_URL, data={
        "client_key": secrets["TIKTOK_CLIENT_KEY"], "client_secret": secrets["TIKTOK_CLIENT_SECRET"],
        "grant_type": "refresh_token", "refresh_token": secrets["TIKTOK_REFRESH_TOKEN"]},
        headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    r.raise_for_status()
    js = r.json()
    new = js.get("refresh_token")
    if new and new != secrets["TIKTOK_REFRESH_TOKEN"]:
        # TikTok peut renouveler le jeton : le workflow le range dans les secrets après l'exécution
        with open(os.environ.get("TIKTOK_TOKEN_OUT", "/tmp/tiktok_new_refresh"), "w") as f:
            f.write(new)
        secrets["TIKTOK_REFRESH_TOKEN"] = new
    return js["access_token"]


def _hdr(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}


def creator_info(tok: str) -> dict:
    r = requests.post(BASE + "/post/publish/creator_info/query/", headers=_hdr(tok), timeout=30)
    r.raise_for_status()
    return r.json()["data"]


def _chunks(size: int, chunk=10_000_000):
    if size <= chunk:
        return size, 1
    return chunk, size // chunk  # le dernier morceau absorbe le reste (règle TikTok)


def post(path: str, caption: str, secrets: dict, mode: str = "draft", privacy: str = "PUBLIC_TO_EVERYONE",
         audited: bool = False) -> str:
    tok = refresh(secrets)
    size = os.path.getsize(path)
    chunk, count = _chunks(size)
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
    if mode == "direct":
        info = creator_info(tok)
        if not audited:
            privacy = "SELF_ONLY"
        if privacy not in info.get("privacy_level_options", []):
            raise RuntimeError(f"niveau de confidentialité {privacy} non proposé : {info.get('privacy_level_options')}")
        body = {"post_info": {"title": caption[:2200], "privacy_level": privacy, "disable_comment": False,
                              "disable_duet": False, "disable_stitch": False, "is_aigc": False},
                "source_info": source}
        url = BASE + "/post/publish/video/init/"
    else:
        body = {"source_info": source}
        url = BASE + "/post/publish/inbox/video/init/"
    r = requests.post(url, headers=_hdr(tok), json=body, timeout=30)
    r.raise_for_status()
    data = r.json()["data"]
    upload_url, publish_id = data["upload_url"], data["publish_id"]
    with open(path, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            part = f.read(end - start + 1)
            rr = requests.put(upload_url, data=part, timeout=300, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(part)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            rr.raise_for_status()
    return publish_id


def status(publish_id: str, secrets: dict) -> dict:
    tok = refresh(secrets)
    r = requests.post(BASE + "/post/publish/status/fetch/", headers=_hdr(tok),
                      json={"publish_id": publish_id}, timeout=30)
    r.raise_for_status()
    return r.json()["data"]


def stats(video_ids: list[str], secrets: dict) -> list[dict]:
    """Nécessite le scope video.list. TikTok ne fournit pas la rétention par cette API."""
    tok = refresh(secrets)
    r = requests.post(BASE + "/video/query/", params={
        "fields": "id,title,view_count,like_count,comment_count,share_count,duration,create_time"},
        headers=_hdr(tok), json={"filters": {"video_ids": video_ids[:20]}}, timeout=30)
    r.raise_for_status()
    return r.json()["data"]["videos"]
