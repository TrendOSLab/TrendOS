"""流量分 /100 = 前3秒钩子25 + 画面实证20 + 受众热度20 + 收藏讨论20 + 时效稀缺15 + 跨平台同热加分."""
from __future__ import annotations

import math
import re
import time

from . import config, db

HOOK_WORDS = ["刚刚", "突发", "首次", "第一", "免费", "开源", "炸", "爆", "震惊", "终于", "官宣", "重磅", "神器", "秒",
              "暴涨", "暴跌", "封神", "全网", "史上", "居然", "竟然", "曝光", "揭秘", "breaking", "just", "first", "free",
              "open source", "launch", "introducing", "new", "insane", "huge", "massive", "wow", "🚨", "🔥"]


def _kw_hit(t: str, w: str) -> bool:
    wl = w.lower()
    if len(wl) <= 4 and wl.isascii() and wl.isalnum():
        return re.search(rf"\b{re.escape(wl)}\b", t) is not None
    return wl in t


def classify(text: str) -> str:
    t = text.lower()
    cats = config.get()["categories"]
    scores = {k: sum(1 for w in words if _kw_hit(t, w)) for k, words in cats.items()}
    best = max(scores, key=scores.get) if scores else None
    return best if best and scores[best] > 0 else "泛流量"


def is_risky(text: str) -> bool:
    return any(w and w in text for w in config.get()["risk"]["keywords"])


def hook_score(title: str) -> int:
    t = title.lower()
    s = 8
    n = len(title)
    s += 5 if 12 <= n <= 80 else (2 if n <= 140 else 0)
    s += min(6, 3 * sum(1 for w in HOOK_WORDS if w in t))
    if re.search(r"\d", title):
        s += 3
    if re.search(r"[？?！!]", title):
        s += 3
    return min(25, s)


def visual_score(it: dict) -> int:
    if it.get("video"):
        return 20
    img = it.get("image") or ""
    if img:
        if "opengraph.githubassets" in img:
            return 9
        return 15
    return 4


def heat_score(heat: int, pool: list[int]) -> int:
    """在同源中的分位数（避免抖音几百万热度碾压 HN 几百分）."""
    if not pool or heat <= 0:
        return 4
    rank = sum(1 for h in pool if h <= heat) / len(pool)
    return int(4 + 16 * rank)


def engage_score(it: dict) -> int:
    m = it.get("metrics") or {}
    views, likes = m.get("views") or 0, m.get("likes") or 0
    saves = (m.get("bookmarks") or 0) + (m.get("rts") or 0)
    replies = m.get("replies") or 0
    if views:
        r = (likes + saves * 3 + replies * 2) / views
        return int(min(20, 6 + r * 400))
    if likes or replies or saves:
        return int(min(20, 6 + math.log10(1 + likes + saves * 3 + replies * 2) * 3))
    rank = m.get("rank")
    if rank:
        return int(max(6, 18 - rank * 0.3))
    if m.get("stars_today") or m.get("stars_per_day"):
        return int(min(20, 8 + math.log10(1 + (m.get("stars_today") or m.get("stars_per_day"))) * 4))
    return 8


def fresh_score(published: float) -> int:
    age_h = max(0, (time.time() - (published or time.time())) / 3600)
    for lim, s in ((1, 15), (3, 13), (6, 11), (12, 8), (24, 6), (72, 3)):
        if age_h <= lim:
            return s
    return 1


def score_batch(items: list[dict]) -> None:
    by_src: dict[str, list[int]] = {}
    for it in items:
        by_src.setdefault(it["source"], []).append(it.get("heat") or 0)
    now = time.time()
    for it in items:
        text = f"{it.get('title', '')} {it.get('content', '')}"
        d = {
            "hook": hook_score(it.get("title") or ""),
            "visual": visual_score(it),
            "heat": heat_score(it.get("heat") or 0, by_src[it["source"]]),
            "engage": engage_score(it),
            "fresh": fresh_score(it.get("published_at")),
        }
        it["score_detail"] = d
        it["score"] = sum(d.values())
        it["category"] = classify(text)
        it["risky"] = int(is_risky(text))
        it["fetched_at"] = now


# ------------------------------------------------------------------ cross-platform clustering
_STOP = {"the", "and", "for", "with", "that", "this", "from", "your", "are", "how", "why", "what", "new", "open",
         "source", "free", "app", "tool", "github", "video", "using", "into", "about", "more", "just", "over"}


def _tokens(title: str) -> set[str]:
    clean = re.sub(r"【[^】]+】", "", title or "").lower()
    en = {w for w in re.findall(r"[a-z][a-z0-9\-]{2,}", clean) if w not in _STOP}
    zh_chunks = re.findall(r"[\u4e00-\u9fff]{2,}", clean)
    zh = set()
    for ch in zh_chunks:
        for i in range(len(ch) - 1):
            zh.add(ch[i:i + 2])
    return en | zh


def cluster_recent() -> int:
    """检测近 24h 内跨平台同时上榜的热点，打上 cluster_sources 并给流量分加权。"""
    since = time.time() - 24 * 3600
    rows = db.q("SELECT id, source, source_label, title, score, score_detail, extra FROM items "
                "WHERE status!='ignored' AND published_at>?", (since,))
    toks = {r["id"]: _tokens(r["title"]) for r in rows}
    updated = 0
    for r in rows:
        t1 = toks[r["id"]]
        if len(t1) < 2:
            continue
        peers = {r["source_label"]}
        for o in rows:
            if o["source"] == r["source"]:
                continue
            t2 = toks[o["id"]]
            if not t2:
                continue
            inter = t1 & t2
            # 中文双字词命中 >=3 或 Jaccard >= 0.35 判定同热点
            if len(inter) >= 3 or (len(inter) >= 2 and len(inter) / min(len(t1), len(t2)) >= 0.45):
                peers.add(o["source_label"])
        cnt = len(peers)
        extra = r["extra"] if isinstance(r["extra"], dict) else {}
        old_cnt = extra.get("cluster_count", 1)
        if cnt > 1 or old_cnt > 1:
            extra["cluster_count"] = cnt
            extra["cluster_sources"] = sorted(peers)
            base = sum((r["score_detail"] or {}).values()) or r["score"]
            boost = min(15, (cnt - 1) * 6) if cnt > 1 else 0
            new_score = min(100, base + boost)
            db.exe("UPDATE items SET score=?, extra=? WHERE id=?", (new_score, db.dumps(extra), r["id"]))
            if cnt > 1:
                updated += 1
    return updated
