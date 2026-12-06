"""抓取调度：并发抓普通源，X 源串行 + 随机抖动."""
from __future__ import annotations

import asyncio
import random
import time
import traceback

from . import config, db, scoring
from .sources import SOURCES

_running: set[str] = set()
_last: dict[str, float] = {}


async def fetch_one(name: str) -> int:
    if name in _running:
        return 0
    _running.add(name)
    label, _, _, fn, _ = SOURCES[name]
    try:
        items = await fn()
        scoring.score_batch(items)
        new = sum(db.upsert_item(it) for it in items)
        db.log_fetch(name, True, len(items), f"新增 {new}")
        return new
    except Exception as e:
        db.log_fetch(name, False, 0, str(e))
        print(f"[fetch] {name} failed: {e}")
        return 0
    finally:
        _last[name] = time.time()
        _running.discard(name)


async def refresh(names: list[str]) -> dict:
    names = [n for n in names if n in SOURCES]
    normal = [n for n in names if not SOURCES[n][4]]
    xs = [n for n in names if SOURCES[n][4]]

    async def x_seq():
        res = {}
        for n in xs:
            res[n] = await fetch_one(n)
        return res

    results = await asyncio.gather(*(fetch_one(n) for n in normal), x_seq())
    out = dict(zip(normal, results[:-1]))
    out.update(results[-1])
    db.prune(config.get()["fetch"]["keep_hours"])
    try:
        scoring.cluster_recent()
    except Exception:
        pass
    if config.get()["llm"].get("auto_translate"):
        try:
            from . import rewrite
            await rewrite.translate_batch(limit=15)
        except Exception:
            pass
    return out


async def loop() -> None:
    await asyncio.sleep(3)
    while True:
        try:
            cfg = config.get()["fetch"]
            now = time.time()
            due = []
            for n in cfg["enabled_sources"]:
                if n not in SOURCES:
                    continue
                iv = (cfg["x_interval_min"] if SOURCES[n][4] else cfg["interval_min"]) * 60
                iv *= random.uniform(0.85, 1.15)  # 抖动，避免整点特征
                if now - _last.get(n, 0) > iv:
                    due.append(n)
            if due:
                await refresh(due)
        except Exception:
            traceback.print_exc()
        await asyncio.sleep(30)
