"""Tiny SQLite layer (stdlib only)."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any, Iterable

from . import config

_lock = threading.RLock()
_conn = sqlite3.connect(config.DATA / "xpulse.db", check_same_thread=False)
_conn.row_factory = sqlite3.Row
_conn.execute("PRAGMA journal_mode=WAL")

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, source TEXT, source_label TEXT, ext_id TEXT,
  title TEXT, content TEXT, author TEXT, author_handle TEXT, url TEXT,
  image TEXT, video TEXT, heat INTEGER DEFAULT 0, metrics TEXT DEFAULT '{}',
  published_at REAL, fetched_at REAL, category TEXT, score INTEGER DEFAULT 0,
  score_detail TEXT DEFAULT '{}', risky INTEGER DEFAULT 0, status TEXT DEFAULT 'new',
  extra TEXT DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_items_pub ON items(published_at);
CREATE INDEX IF NOT EXISTS idx_items_src ON items(source);
CREATE TABLE IF NOT EXISTS rewrites (item_id TEXT PRIMARY KEY, data TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS comments (item_id TEXT PRIMARY KEY, data TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, status TEXT, priority INTEGER DEFAULT 0,
  created_at REAL, updated_at REAL, outputs TEXT DEFAULT '{}', log TEXT DEFAULT '', error TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, name TEXT, cookies TEXT,
  status TEXT DEFAULT 'ok', last_used REAL DEFAULT 0, cooldown_until REAL DEFAULT 0, fails INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS fetch_log (source TEXT PRIMARY KEY, ok INTEGER, count INTEGER, msg TEXT, at REAL);
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, platform TEXT, category TEXT,
  title TEXT, url TEXT, posted_at REAL, views INTEGER DEFAULT 0, likes INTEGER DEFAULT 0, note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, shop TEXT DEFAULT '', category TEXT DEFAULT '其他',
  price TEXT DEFAULT '', sales TEXT DEFAULT '', url TEXT DEFAULT '', note TEXT DEFAULT '', created_at REAL
);
CREATE INDEX IF NOT EXISTS idx_prod_cat ON products(category);
CREATE TABLE IF NOT EXISTS deals (
  id TEXT PRIMARY KEY, source TEXT NOT NULL, ext_id TEXT NOT NULL,
  title TEXT NOT NULL, url TEXT NOT NULL, author TEXT DEFAULT '', summary TEXT DEFAULT '',
  published_at REAL NOT NULL, time_estimated INTEGER DEFAULT 0, fetched_at REAL NOT NULL,
  is_tutorial INTEGER DEFAULT 0, deal_types TEXT DEFAULT '[]', focus_tags TEXT DEFAULT '[]',
  ai_gateway INTEGER DEFAULT 0, quality_score REAL DEFAULT 0, fresh_score REAL DEFAULT 0,
  rank_score REAL DEFAULT 0, is_read INTEGER DEFAULT 0,
  verified_lag_h REAL DEFAULT 0, extra TEXT DEFAULT '{}',
  UNIQUE(source, ext_id)
);
CREATE INDEX IF NOT EXISTS idx_deals_rank ON deals(rank_score DESC);
CREATE TABLE IF NOT EXISTS deals_meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS competitors (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, platform TEXT DEFAULT '小红书',
  handle_url TEXT DEFAULT '', niche TEXT DEFAULT '', hooks TEXT DEFAULT '[]',
  samples TEXT DEFAULT '[]', style_prompt TEXT DEFAULT '', created_at REAL
);
CREATE TABLE IF NOT EXISTS articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT DEFAULT '', title TEXT NOT NULL,
  cover TEXT DEFAULT '', variants TEXT DEFAULT '{}', prev_variants TEXT DEFAULT '{}',
  scheduled_date TEXT DEFAULT '', status TEXT DEFAULT 'draft', updated_at REAL
);
CREATE TABLE IF NOT EXISTS ai_backends (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL DEFAULT 'text',
  name TEXT NOT NULL, provider TEXT DEFAULT 'custom',
  base_url TEXT NOT NULL, api_key TEXT DEFAULT '', model TEXT NOT NULL,
  is_active INTEGER DEFAULT 0, enabled INTEGER DEFAULT 1, priority INTEGER DEFAULT 10,
  extra TEXT DEFAULT '{}', created_at REAL
);
CREATE TABLE IF NOT EXISTS prompts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL DEFAULT 'image',
  title TEXT NOT NULL, category TEXT DEFAULT '通用', content TEXT NOT NULL,
  preview_hint TEXT DEFAULT '', starred INTEGER DEFAULT 0, used_count INTEGER DEFAULT 0,
  created_at REAL
);
CREATE TABLE IF NOT EXISTS inspirations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
  tags TEXT DEFAULT '[]', source_hint TEXT DEFAULT '', status TEXT DEFAULT 'inbox',
  created_at REAL
);
CREATE TABLE IF NOT EXISTS image_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, prompt TEXT NOT NULL,
  style TEXT DEFAULT '', ratio TEXT DEFAULT '16:9', url TEXT NOT NULL,
  backend_name TEXT DEFAULT '', extra TEXT DEFAULT '{}', created_at REAL
);
CREATE TABLE IF NOT EXISTS deconstructions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT DEFAULT '',
  title TEXT NOT NULL, url TEXT DEFAULT '', platform TEXT DEFAULT '',
  data TEXT DEFAULT '{}', created_at REAL
);
CREATE TABLE IF NOT EXISTS agent_skills (
  id INTEGER PRIMARY KEY AUTOINCREMENT, skill_id TEXT NOT NULL,
  name TEXT NOT NULL, source TEXT NOT NULL, category TEXT DEFAULT '编程与架构',
  installs INTEGER DEFAULT 0, weekly_total INTEGER DEFAULT 0,
  is_official INTEGER DEFAULT 0, install_cmd TEXT DEFAULT '',
  url TEXT DEFAULT '', github_url TEXT DEFAULT '',
  starred INTEGER DEFAULT 0, updated_at REAL,
  UNIQUE(source, skill_id)
);
"""
_conn.executescript(SCHEMA)

# 安全增量迁移：为 prompts 表补齐图文画廊与外部抓取字段（兼容已有数据库）
for _col_ddl in (
    "ALTER TABLE prompts ADD COLUMN cover TEXT DEFAULT ''",
    "ALTER TABLE prompts ADD COLUMN model TEXT DEFAULT ''",
    "ALTER TABLE prompts ADD COLUMN ratio TEXT DEFAULT ''",
    "ALTER TABLE prompts ADD COLUMN source_url TEXT DEFAULT ''",
    "ALTER TABLE prompts ADD COLUMN ext_id TEXT DEFAULT ''",
    "ALTER TABLE prompts ADD COLUMN likes INTEGER DEFAULT 0",
    "ALTER TABLE agent_skills ADD COLUMN weekly_series TEXT DEFAULT '[]'",
):
    try:
        _conn.execute(_col_ddl)
    except sqlite3.OperationalError:
        pass
_conn.commit()

JSON_COLS = {"metrics", "score_detail", "extra", "outputs", "data", "cookies", "value", "deal_types", "focus_tags", "hooks", "samples", "variants", "prev_variants", "tags", "weekly_series"}


def _row(r: sqlite3.Row | None) -> dict | None:
    if r is None:
        return None
    d = dict(r)
    for k in JSON_COLS & d.keys():
        try:
            d[k] = json.loads(d[k]) if d[k] else {}
        except Exception:
            pass
    return d


def q(sql: str, args: Iterable[Any] = ()) -> list[dict]:
    with _lock:
        return [_row(r) for r in _conn.execute(sql, tuple(args)).fetchall()]


def one(sql: str, args: Iterable[Any] = ()) -> dict | None:
    with _lock:
        return _row(_conn.execute(sql, tuple(args)).fetchone())


def exe(sql: str, args: Iterable[Any] = ()) -> int:
    with _lock:
        cur = _conn.execute(sql, tuple(args))
        _conn.commit()
        return cur.lastrowid


def dumps(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


# ---------- settings ----------
def kv_get(key: str, default=None):
    r = one("SELECT value FROM settings WHERE key=?", (key,))
    return r["value"] if r else default


def kv_set(key: str, v) -> None:
    exe("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, dumps(v)))


def load_settings() -> dict:
    r = one("SELECT value FROM settings WHERE key='config'")
    return r["value"] if r else {}


def save_settings(v: dict) -> None:
    exe("INSERT OR REPLACE INTO settings(key,value) VALUES('config',?)", (dumps(v),))


# ---------- items ----------
ITEM_FIELDS = ["id", "source", "source_label", "ext_id", "title", "content", "author", "author_handle", "url",
               "image", "video", "heat", "metrics", "published_at", "fetched_at", "category", "score",
               "score_detail", "risky", "extra"]


def upsert_item(it: dict) -> bool:
    """Insert or refresh an item. Keeps user status and cached extra fields (e.g. zh_title, custom image)."""
    exists = one("SELECT id, extra, image FROM items WHERE id=?", (it["id"],))
    if exists:
        old_extra = exists.get("extra") if isinstance(exists.get("extra"), dict) else {}
        new_extra = it.get("extra") if isinstance(it.get("extra"), dict) else {}
        merged_extra = {**old_extra, **new_extra}
        if old_extra.get("zh_title") and not new_extra.get("zh_title"):
            merged_extra["zh_title"] = old_extra["zh_title"]
        it["extra"] = merged_extra
        if old_extra.get("custom_image") and exists.get("image"):
            it["image"] = exists["image"]
    vals = [dumps(it.get(f)) if f in JSON_COLS else it.get(f) for f in ITEM_FIELDS]
    if exists:
        sets = ",".join(f"{f}=?" for f in ITEM_FIELDS[1:] if f != "published_at")
        v2 = [v for f, v in zip(ITEM_FIELDS, vals) if f not in ("id", "published_at")]
        exe(f"UPDATE items SET {sets} WHERE id=?", (*v2, it["id"]))
        return False
    exe(f"INSERT INTO items({','.join(ITEM_FIELDS)}) VALUES({','.join('?' * len(ITEM_FIELDS))})", vals)
    return True


def prune(keep_hours: int) -> None:
    cut = time.time() - keep_hours * 3600
    exe("DELETE FROM items WHERE fetched_at<? AND status NOT IN ('starred') "
        "AND id NOT IN (SELECT item_id FROM jobs) AND id NOT IN (SELECT item_id FROM rewrites)", (cut,))


def log_fetch(source: str, ok: bool, count: int, msg: str = "") -> None:
    exe("INSERT OR REPLACE INTO fetch_log(source,ok,count,msg,at) VALUES(?,?,?,?,?)",
        (source, int(ok), count, msg[:500], time.time()))
