"""Historique SQLite : vidéos, publications (anti-doublon), statistiques, erreurs, inspirations."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos(
  episode_id TEXT PRIMARY KEY, slug TEXT, title TEXT, path TEXT, sha256 TEXT,
  category TEXT, hook_type TEXT, duration REAL, status TEXT, verify_json TEXT, qc_json TEXT,
  created_at TEXT, spec_hash TEXT);
CREATE TABLE IF NOT EXISTS publications(
  id INTEGER PRIMARY KEY AUTOINCREMENT, episode_id TEXT, platform TEXT, sha256 TEXT,
  remote_id TEXT, status TEXT, scheduled_for TEXT, created_at TEXT,
  UNIQUE(platform, sha256), UNIQUE(platform, episode_id));
CREATE TABLE IF NOT EXISTS stats(
  id INTEGER PRIMARY KEY AUTOINCREMENT, episode_id TEXT, platform TEXT, fetched_at TEXT,
  views INTEGER, avg_view_pct REAL, avg_view_s REAL, shares INTEGER, likes INTEGER,
  comments INTEGER, subs_gained INTEGER, raw_json TEXT);
CREATE TABLE IF NOT EXISTS errors(
  id INTEGER PRIMARY KEY AUTOINCREMENT, episode_id TEXT, stage TEXT, message TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS inspirations(
  url TEXT PRIMARY KEY, platform TEXT, title TEXT, channel TEXT, views INTEGER,
  published_at TEXT, fetched_at TEXT, notes TEXT);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    try:
        con.execute("ALTER TABLE videos ADD COLUMN spec_hash TEXT")
    except sqlite3.OperationalError:
        pass
    return con


def spec_hash(spec: dict) -> str:
    clean = {k: v for k, v in spec.items() if not k.startswith("_")}
    return hashlib.sha256(json.dumps(clean, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def log_error(con, episode_id, stage, message):
    con.execute("INSERT INTO errors(episode_id, stage, message, created_at) VALUES(?,?,?,?)",
                (episode_id, stage, str(message)[:2000], now()))
    con.commit()


def upsert_video(con, spec, path, digest, duration, status, verify, qc):
    con.execute("""INSERT INTO videos VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
      ON CONFLICT(episode_id) DO UPDATE SET path=excluded.path, sha256=excluded.sha256,
      duration=excluded.duration, status=excluded.status, verify_json=excluded.verify_json,
      qc_json=excluded.qc_json, spec_hash=excluded.spec_hash""",
                (spec["id"], spec["slug"], spec["title"], path, digest, spec.get("category"),
                 spec.get("hook_type"), duration, status, json.dumps(verify, ensure_ascii=False),
                 json.dumps(qc, ensure_ascii=False), now(), spec_hash(spec)))
    con.commit()


def already_published(con, platform, episode_id, digest) -> bool:
    r = con.execute("""SELECT 1 FROM publications WHERE platform=? AND (episode_id=? OR sha256=?)
                       AND status IN ('published','processing','draft_sent','private_locked')""",
                    (platform, episode_id, digest)).fetchone()
    return r is not None


def record_publication(con, episode_id, platform, digest, remote_id, status):
    con.execute("""INSERT INTO publications(episode_id, platform, sha256, remote_id, status, created_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(platform, episode_id) DO UPDATE SET remote_id=excluded.remote_id,
                   status=excluded.status, sha256=excluded.sha256, created_at=excluded.created_at""",
                (episode_id, platform, digest, remote_id, status, now()))
    con.commit()
