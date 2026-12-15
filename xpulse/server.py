"""FastAPI app: REST API + static dashboard (星脉 StarPulse)."""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import socket
import subprocess
import time
from contextlib import asynccontextmanager

import httpx
from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__, comfy, config, creator, creator_hub, db, deals, fetcher, llm, notify, opencli_bridge, pipeline, products, publish, reader, rewrite, scoring, video, visual
from .sources import PRESETS, SOURCES
from .sources.x_source import TWEET_URL_RE, cdp_alive, fetch_tweet, sync_cookie_from_cdp
from .util import client, short_hash, strip_html

config.load(db.load_settings())


@asynccontextmanager
async def lifespan(app):
    db.exe("UPDATE jobs SET status='queued' WHERE status='rendering'")
    tasks = [
        asyncio.create_task(fetcher.loop()),
        asyncio.create_task(pipeline.scheduler_loop()),
        asyncio.create_task(deals.loop()),
        asyncio.create_task(notify.loop()),
    ]
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="TrendOS · 爆款中枢", version=__version__, lifespan=lifespan)
WEB = config.ROOT / "web"
WARROOM = config.ROOT / "warroom"
app.mount("/static", StaticFiles(directory=WEB), name="static")
app.mount("/files", StaticFiles(directory=config.DATA), name="files")
if WARROOM.exists():
    app.mount("/warroom", StaticFiles(directory=WARROOM, html=True), name="warroom")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


# ------------------------------------------------------------------ items
@app.get("/api/items")
def items(cat: str = "", source: str = "", sort: str = "score", hours: int = 24, img: int = 0, safe: int = 1,
          q: str = "", status: str = "", limit: int = 120, min_score: int = 0):
    where, args = ["1=1"], []
    if status:
        where.append("status=?"); args.append(status)
    else:
        where.append("status!='ignored'")
    if cat:
        where.append("category=?"); args.append(cat)
    if source:
        where.append("source=?"); args.append(source)
    if hours:
        where.append("(published_at>? OR source='manual')"); args.append(time.time() - hours * 3600)
    if img:
        where.append("(image IS NOT NULL AND image!='')")
    if safe:
        where.append("risky=0")
    if min_score:
        where.append("score>=?"); args.append(min_score)
    if q:
        where.append("(title LIKE ? OR author LIKE ? OR content LIKE ? OR extra LIKE ?)"); args += [f"%{q}%"] * 4
    order = {"new": "published_at DESC", "score": "score DESC, published_at DESC", "heat": "heat DESC"}.get(sort, "score DESC")
    rows = db.q(f"SELECT * FROM items WHERE {' AND '.join(where)} ORDER BY {order} LIMIT ?", (*args, limit))
    rw = {r["item_id"] for r in db.q("SELECT item_id, data FROM rewrites") if not (r["data"] or {}).get("_fallback")}
    jobs = {r["item_id"]: r["status"] for r in db.q("SELECT item_id,status FROM jobs")}
    for r in rows:
        r["has_rewrite"] = r["id"] in rw
        r["job_status"] = jobs.get(r["id"])
    return rows


@app.get("/api/items/{item_id:path}/detail")
def item_detail(item_id: str):
    it = db.one("SELECT * FROM items WHERE id=?", (item_id,))
    if not it:
        raise HTTPException(404)
    it["rewrite"] = (db.one("SELECT data FROM rewrites WHERE item_id=?", (item_id,)) or {}).get("data")
    it["comments"] = (db.one("SELECT data FROM comments WHERE item_id=?", (item_id,)) or {}).get("data")
    return it


@app.post("/api/items/{item_id:path}/status")
def item_status(item_id: str, body: dict = Body(...)):
    db.exe("UPDATE items SET status=? WHERE id=?", (body.get("status", "new"), item_id))
    return {"ok": True}


@app.post("/api/items/{item_id:path}/rewrite")
async def item_rewrite(item_id: str, force: int = 0):
    try:
        return await rewrite.rewrite(item_id, bool(force))
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/items/{item_id:path}/comments")
async def item_comments(item_id: str, force: int = 0):
    try:
        return await rewrite.comments(item_id, bool(force))
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/items/{item_id:path}/visual")
async def item_visual(item_id: str, force_shot: int = 0):
    try:
        return await visual.capture_item(item_id, bool(force_shot))
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/visual/batch")
async def visual_batch(body: dict = Body(default={})):
    limit = int(body.get("limit", 8))
    rows = db.q(
        "SELECT id FROM items WHERE status!='ignored' AND (image IS NULL OR image='' OR image LIKE '%opengraph.githubassets%') "
        "ORDER BY score DESC, published_at DESC LIMIT ?", (limit,)
    )
    ok = 0
    for r in rows:
        try:
            await visual.capture_item(r["id"])
            ok += 1
        except Exception:
            pass
    return {"ok": True, "captured": ok, "total": len(rows)}


@app.post("/api/translate_batch")
async def translate_batch(body: dict = Body(default={})):
    try:
        n = await rewrite.translate_batch(int(body.get("limit", 20)))
        return {"ok": True, "translated": n}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/refresh")
async def refresh(body: dict = Body(default={})):
    names = body.get("sources") or PRESETS.get(body.get("preset", "all"), PRESETS["all"])[1]
    if body.get("background", True):
        asyncio.create_task(fetcher.refresh(names))
        return {"ok": True, "started": names}
    return await fetcher.refresh(names)


@app.post("/api/import")
async def import_link(body: dict = Body(...)):
    url = (body.get("url") or "").strip()
    if not url:
        raise HTTPException(400, "url 为空")
    try:
        if TWEET_URL_RE.search(url) or url.isdigit():
            it = await fetch_tweet(url)
        else:
            rd = await reader.fetch_clean_markdown(url)
            title = rd.get("title") or url[:80]
            content = rd.get("markdown") or title
            img = (rd.get("images") or [None])[0]
            it = {"id": f"manual:{short_hash(url)}", "source": "manual", "source_label": "手工贴链",
                  "ext_id": short_hash(url), "title": title, "content": content[:2600],
                  "author": re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url), "author_handle": "", "url": url,
                  "image": img, "video": None, "heat": 0, "metrics": {}, "published_at": time.time(),
                  "extra": {"via": rd.get("via", "local")}}
        scoring.score_batch([it])
        db.upsert_item(it)
        db.exe("UPDATE items SET published_at=? WHERE id=?", (time.time(), it["id"]))
        return it
    except Exception as e:
        raise HTTPException(500, f"导入失败: {e}")


# ------------------------------------------------------------------ Chrome 9222 one-click launcher
@app.post("/api/chrome/start")
async def start_chrome():
    cfg = config.get()["x"]["cdp_url"]
    if await cdp_alive(cfg):
        return {"ok": True, "msg": "Chrome 9222 已在线"}
    script = config.ROOT / "start_chrome.sh"
    if not script.exists():
        raise HTTPException(404, "未找到 start_chrome.sh")
    subprocess.Popen(["bash", str(script)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(10):
        await asyncio.sleep(0.5)
        if await cdp_alive(cfg):
            return {"ok": True, "msg": "Chrome 9222 已启动并在线"}
    return {"ok": True, "msg": "已拉起 Chrome，请等待 2 秒刷新状态"}


# ------------------------------------------------------------------ posts (发帖节奏护栏 & 数据回流)
@app.get("/api/posts")
def list_posts():
    return db.q("SELECT * FROM posts ORDER BY posted_at DESC LIMIT 100")


@app.post("/api/posts")
def add_post(body: dict = Body(...)):
    pid = db.exe(
        "INSERT INTO posts(item_id,platform,category,title,url,posted_at,views,likes,note) VALUES(?,?,?,?,?,?,?,?,?)",
        (body.get("item_id", ""), body.get("platform", "X"), body.get("category", "泛流量"),
         body.get("title", ""), body.get("url", ""), time.time(),
         int(body.get("views", 0)), int(body.get("likes", 0)), body.get("note", "")),
    )
    return {"id": pid}


@app.post("/api/posts/{pid}/metrics")
def update_post_metrics(pid: int, body: dict = Body(...)):
    db.exe("UPDATE posts SET views=?, likes=?, note=? WHERE id=?",
           (int(body.get("views", 0)), int(body.get("likes", 0)), body.get("note", ""), pid))
    return {"ok": True}


@app.delete("/api/posts/{pid}")
def del_post(pid: int):
    db.exe("DELETE FROM posts WHERE id=?", (pid,))
    return {"ok": True}


# ------------------------------------------------------------------ meta / status
@app.get("/api/meta")
async def meta():
    since = time.time() - 24 * 3600
    counts = {r["source"]: r["n"] for r in db.q(
        "SELECT source, COUNT(*) n FROM items WHERE status!='ignored' AND (published_at>? OR source='manual') GROUP BY source", (since,))}
    cats = {r["category"]: r["n"] for r in db.q(
        "SELECT category, COUNT(*) n FROM items WHERE status!='ignored' AND published_at>? GROUP BY category", (since,))}
    x_since = time.time() - 7 * 86400
    x_counts = {r["source"]: r["n"] for r in db.q(
        "SELECT source, COUNT(*) n FROM items WHERE status!='ignored' AND source IN ('x_watch','x_search') AND published_at>? GROUP BY source", (x_since,))}
    counts.update(x_counts)
    flog = {r["source"]: r for r in db.q("SELECT * FROM fetch_log")}
    sources = [{"name": k, "label": v[0], "icon": v[1], "group": v[2], "count": counts.get(k, 0),
                "log": flog.get(k)} for k, v in SOURCES.items()]
    if counts.get("manual"):
        sources.append({"name": "manual", "label": "手工贴链", "icon": "📌", "group": "manual", "count": counts["manual"]})
    day0 = time.time() - (time.time() + 8 * 3600) % 86400
    adopted = {}
    for r in db.q("SELECT i.category, COUNT(*) n FROM jobs j JOIN items i ON i.id=j.item_id WHERE j.status='adopted' "
                  "AND j.updated_at>? GROUP BY i.category", (day0,)):
        adopted[r["category"]] = adopted.get(r["category"], 0) + r["n"]
    for r in db.q("SELECT category, COUNT(*) n FROM posts WHERE posted_at>? GROUP BY category", (day0,)):
        adopted[r["category"]] = adopted.get(r["category"], 0) + r["n"]
    last_post = db.one("SELECT * FROM posts WHERE posted_at>? ORDER BY posted_at DESC LIMIT 1", (day0,))
    today_posts = db.one("SELECT COUNT(*) n FROM posts WHERE posted_at>?", (day0,))["n"]
    jobc = {r["status"]: r["n"] for r in db.q("SELECT status, COUNT(*) n FROM jobs GROUP BY status")}
    cfg = config.get()
    cdp, cf = await asyncio.gather(cdp_alive(cfg["x"]["cdp_url"]), comfy.alive())
    accs = db.q("SELECT status, COUNT(*) n FROM accounts WHERE platform='x' GROUP BY status")
    need_vis = db.one("SELECT COUNT(*) n FROM items WHERE status!='ignored' AND (image IS NULL OR image='' OR image LIKE '%opengraph.githubassets%') AND published_at>?", (since,))["n"]
    return {
        "version": __version__, "sources": sources, "presets": {k: v[0] for k, v in PRESETS.items()},
        "categories": cats, "total": sum(counts.values()),
        "ratio": [{"cat": k, "target": v, "done": adopted.get(k, 0)} for k, v in cfg["daily_ratio"].items()],
        "guardrail": {"today_posts": today_posts, "last_post": last_post},
        "jobs": jobc,
        "nav": {
            "today": sum(cfg["daily_ratio"].values()),
            "deals": db.one("SELECT COUNT(*) n FROM deals WHERE is_read=0")["n"],
            "feed": sum(counts.values()),
            "hunt": db.one("SELECT COUNT(*) n FROM items WHERE source IN ('x_watch','x_search','manual') AND published_at>?", (x_since,))["n"],
            "review": jobc.get("review", 0), "queue": jobc.get("queued", 0),
            "visual": need_vis,
            "products": products.list_products(limit=1)["all_total"],
            "starred": db.one("SELECT COUNT(*) n FROM items WHERE status='starred'")["n"],
            "super": db.one("SELECT COUNT(*) n FROM items WHERE status!='ignored'")["n"],
            "drafts": db.one("SELECT COUNT(*) n FROM rewrites")["n"],
            "accounts": sum(a["n"] for a in accs),
        },
        "status": {
            "cdp": cdp, "comfy": cf, "llm": llm.label(), "llm_own": llm.has_key(),
            "codex_cli": bool(llm.local_cli_agent()),
            "backends_text": len(creator_hub.get_ordered_backends("text")),
            "backends_image": len(creator_hub.get_ordered_backends("image")),
            "last_created_at": max(
                (db.one("SELECT MAX(updated_at) m FROM articles") or {}).get("m") or 0,
                (db.one("SELECT MAX(created_at) m FROM rewrites") or {}).get("m") or 0,
                (db.one("SELECT MAX(created_at) m FROM image_logs") or {}).get("m") or 0,
            ),
            "ffmpeg": video.ffmpeg_ok(), "x_accounts": {a["status"]: a["n"] for a in accs},
            "on_battery": pipeline.on_battery(), "rendering": pipeline._render_lock.locked(),
        },
    }


# ------------------------------------------------------------------ drafts & visual studio
@app.get("/api/drafts")
def drafts():
    return db.q("SELECT r.item_id, r.data, r.created_at, i.title, i.source_label, i.image, i.url, i.score "
                "FROM rewrites r JOIN items i ON i.id=r.item_id ORDER BY r.created_at DESC LIMIT 200")


@app.get("/api/visual/list")
def visual_list():
    since = time.time() - 72 * 3600
    return db.q(
        "SELECT * FROM items WHERE status!='ignored' AND published_at>? "
        "ORDER BY CASE WHEN image IS NULL OR image='' OR image LIKE '%opengraph.githubassets%' THEN 0 ELSE 1 END, score DESC LIMIT 60",
        (since,),
    )


# ------------------------------------------------------------------ jobs
@app.get("/api/jobs")
def jobs(status: str = ""):
    where = "WHERE j.status=?" if status else ""
    rows = db.q(f"SELECT j.*, i.title, i.source_label, i.image, i.url, i.score, i.score_detail, i.category, i.source "
                f"FROM jobs j JOIN items i ON i.id=j.item_id {where} ORDER BY j.priority DESC, j.updated_at DESC LIMIT 100",
                (status,) if status else ())
    for r in rows:
        r["rewrite"] = (db.one("SELECT data FROM rewrites WHERE item_id=?", (r["item_id"],)) or {}).get("data")
    return rows


@app.post("/api/jobs")
def add_job(body: dict = Body(...)):
    return {"id": pipeline.enqueue(body["item_id"], int(body.get("priority", 1)))}


@app.post("/api/jobs/{job_id}/run")
async def run_job(job_id: int):
    if pipeline._render_lock.locked():
        db.exe("UPDATE jobs SET priority=99, status='queued' WHERE id=?", (job_id,))
        return {"ok": True, "msg": "GPU 正忙，已插队到第 1 位"}
    asyncio.create_task(pipeline.render(job_id))
    return {"ok": True, "msg": "开始渲染"}


@app.post("/api/jobs/{job_id}/status")
def job_status(job_id: int, body: dict = Body(...)):
    db.exe("UPDATE jobs SET status=?, updated_at=? WHERE id=?", (body["status"], time.time(), job_id))
    return {"ok": True}


@app.delete("/api/jobs/{job_id}")
def del_job(job_id: int):
    db.exe("DELETE FROM jobs WHERE id=?", (job_id,))
    return {"ok": True}


@app.post("/api/jobs/{job_id}/publish")
async def job_publish(job_id: int, body: dict = Body(...)):
    job = db.one("SELECT * FROM jobs WHERE id=?", (job_id,))
    rw = (db.one("SELECT data FROM rewrites WHERE item_id=?", (job["item_id"],)) or {}).get("data") or {}
    plat = body["platform"]
    key = {"douyin": "douyin", "xhs": "xhs", "channels": "douyin", "youtube": "x"}[plat]
    vid = config.DATA / job["outputs"]["videos"][key]
    title, desc = {
        "douyin": (rw.get("douyin_title", ""), rw.get("douyin_title", "")),
        "xhs": (rw.get("xhs_title", ""), rw.get("xhs_body", "")),
        "channels": (rw.get("yt_title", ""), rw.get("douyin_title", "")),
        "youtube": (rw.get("yt_title", ""), rw.get("yt_desc", "")),
    }[plat]
    try:
        return {"ok": True, "msg": await publish.prepare(plat, vid, title, desc)}
    except Exception as e:
        raise HTTPException(500, str(e))


# ------------------------------------------------------------------ settings & accounts
@app.get("/api/settings")
def get_settings():
    return config.get()


@app.post("/api/settings")
def save_settings(body: dict = Body(...)):
    merged = config.deep_merge(db.load_settings(), body)
    db.save_settings(merged)
    config.load(merged)
    return config.get()


def parse_cookies(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("[") or raw.startswith("{"):
        j = json.loads(raw)
        if isinstance(j, list):
            return {c["name"]: c["value"] for c in j if "name" in c}
        return j
    return {k.strip(): v.strip() for k, v in (p.split("=", 1) for p in raw.split(";") if "=" in p)}


@app.get("/api/accounts")
def accounts():
    return db.q("SELECT id, platform, name, status, last_used, cooldown_until, fails FROM accounts ORDER BY id")


@app.post("/api/accounts")
def add_account(body: dict = Body(...)):
    ck = parse_cookies(body.get("cookies", ""))
    if body.get("platform", "x") == "x" and not ("auth_token" in ck and "ct0" in ck):
        raise HTTPException(400, "X Cookie 需要包含 auth_token 和 ct0")
    ck = {k: v for k, v in ck.items() if k in ("auth_token", "ct0", "twid", "kdt", "guest_id")} or ck
    aid = db.exe("INSERT INTO accounts(platform,name,cookies) VALUES(?,?,?)",
                 (body.get("platform", "x"), body.get("name") or "小号", db.dumps(ck)))
    return {"id": aid}


@app.post("/api/accounts/sync_cdp")
async def sync_cdp():
    try:
        ck = await sync_cookie_from_cdp()
        aid = db.exe("INSERT INTO accounts(platform,name,cookies) VALUES('x',?,?)", ("Chrome同步号", db.dumps(ck)))
        return {"ok": True, "id": aid, "msg": "已从 9222 Chrome 同步 X Cookie，可点击「测试」验证"}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/accounts/{aid}/test")
async def test_account(aid: int):
    from twikit import Client
    acc = db.one("SELECT * FROM accounts WHERE id=?", (aid,))
    c = Client("en-US")
    c.set_cookies(acc["cookies"])
    try:
        u = await c.user()
        db.exe("UPDATE accounts SET status='ok', fails=0, cooldown_until=0, name=? WHERE id=?",
               (f"@{u.screen_name}", aid))
        return {"ok": True, "user": u.screen_name}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


@app.post("/api/accounts/{aid}/reset")
def reset_account(aid: int):
    db.exe("UPDATE accounts SET status='ok', fails=0, cooldown_until=0 WHERE id=?", (aid,))
    return {"ok": True}


@app.delete("/api/accounts/{aid}")
def del_account(aid: int):
    db.exe("DELETE FROM accounts WHERE id=?", (aid,))
    return {"ok": True}


# ------------------------------------------------------------------ 小红书选品参考
@app.get("/api/products")
def api_products(cat: str = "", q: str = "", page: int = 1, limit: int = 60):
    return products.list_products(cat=cat, q=q, page=page, limit=limit)


@app.post("/api/products")
def api_add_product(body: dict = Body(...)):
    title = (body.get("title") or "").strip()
    if not title:
        raise HTTPException(400, "商品名称为空")
    cat = (body.get("category") or "").strip() or products.categorize(title)
    pid = db.exe(
        "INSERT INTO products(title,shop,category,price,sales,url,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (title, body.get("shop", ""), cat, body.get("price", ""), body.get("sales", ""),
         body.get("url", ""), body.get("note", ""), time.time()),
    )
    return {"id": pid}


@app.post("/api/products/import")
def api_import_products(body: dict = Body(...)):
    try:
        n = products.import_bulk(body.get("raw", ""))
        return {"ok": True, "added": n}
    except Exception as e:
        raise HTTPException(400, f"导入失败: {e}")


@app.post("/api/products/crawl")
async def api_crawl_products(body: dict = Body(...)):
    kw = (body.get("keyword") or "").strip()
    if not kw:
        raise HTTPException(400, "请输入采集关键词")
    try:
        n = await products.crawl_xhs_products(kw, body.get("category", ""))
        return {"ok": True, "added": n}
    except Exception as e:
        raise HTTPException(500, f"采集失败: {e}")


@app.post("/api/products/{pid}/copy")
async def api_product_copy(pid: int):
    try:
        return await products.gen_promo_copy(pid)
    except Exception as e:
        raise HTTPException(500, str(e))


@app.delete("/api/products/{pid}")
def api_del_product(pid: int):
    db.exe("DELETE FROM products WHERE id=?", (pid,))
    return {"ok": True}


# ------------------------------------------------------------------ 今日作战台（产品主线）
def _today_picks() -> dict:
    cfg = config.get()
    since = time.time() - 24 * 3600
    day0 = time.time() - (time.time() + 8 * 3600) % 86400
    posted = {r["item_id"] for r in db.q("SELECT item_id FROM posts WHERE posted_at>?", (day0,)) if r["item_id"]}
    rw = {r["item_id"] for r in db.q("SELECT item_id, data FROM rewrites") if not (r["data"] or {}).get("_fallback")}
    jobs = {r["item_id"]: r for r in db.q("SELECT item_id, id, status FROM jobs")}
    groups = []
    for cat, target in cfg["daily_ratio"].items():
        rows = db.q("SELECT * FROM items WHERE category=? AND status!='ignored' AND risky=0 AND published_at>? "
                    "ORDER BY score DESC LIMIT 40", (cat, since))
        picks, seen = [], set()
        for r in rows:
            key = re.sub(r"【[^】]+】", "", r["title"])[:14]
            if key in seen:
                continue
            seen.add(key)
            j = jobs.get(r["id"])
            r["stage"] = ("posted" if r["id"] in posted else
                          "video" if j and j["status"] in ("review", "adopted") else
                          "copy" if r["id"] in rw else "todo")
            r["job"] = j
            picks.append(r)
            if len(picks) >= target + 2:  # 多给 2 条备选
                break
        done = sum(1 for p in picks if p["stage"] == "posted")
        groups.append({"cat": cat, "target": target, "done": min(done, target), "picks": picks})
    return {"groups": groups}


@app.get("/api/today")
def today():
    return _today_picks()


@app.post("/api/today/prepare")
async def today_prepare():
    """一键备齐今日文案：给每个分类的主推条目并发生成 4 轨文案。"""
    data = _today_picks()
    todo = [p["id"] for g in data["groups"] for p in g["picks"][:g["target"]] if p["stage"] == "todo"]
    sem = asyncio.Semaphore(3)
    ok = 0

    async def one(iid):
        nonlocal ok
        async with sem:
            try:
                await rewrite.rewrite(iid)
                ok += 1
            except Exception:
                pass

    await asyncio.gather(*(one(i) for i in todo))
    return {"ok": True, "prepared": ok, "total": len(todo)}


# ------------------------------------------------------------------ Creator OS 套件（低粉爆文 / 去AI味 / 公众号排版 / 贴图复刻 / 手机访问）
@app.get("/api/burst")
def api_burst(platform: str = "xhs_dy", subcat: str = "", q: str = "", sort: str = "burst", limit: int = 80):
    return creator.burst_list(platform=platform, subcat=subcat, q=q, sort=sort, limit=limit)


@app.post("/api/burst/mine")
async def api_burst_mine(body: dict = Body(...)):
    kw = (body.get("keyword") or "").strip()
    if not kw:
        raise HTTPException(400, "请输入要挖掘的赛道关键词")
    return await creator.mine_xhs_douyin(kw)


@app.get("/api/burst/csv")
def api_burst_csv(platform: str = "xhs_dy", subcat: str = "", q: str = ""):
    data = creator.burst_csv(platform=platform, subcat=subcat, q=q)
    return Response(data.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=trendos_burst.csv"})


@app.post("/api/humanize")
async def api_humanize(body: dict = Body(...)):
    text = (body.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "请先粘贴需要去 AI 味的文案")
    return await creator.humanize(text, body.get("style", "wechat"), body.get("intensity", "medium"))


@app.post("/api/wechat/format")
def api_wechat_format(body: dict = Body(...)):
    return {
        "html": creator.render_wechat_html(
            body.get("md", ""), body.get("theme", "emerald"),
            int(body.get("font_size", 15)), bool(body.get("footer_card", True)),
        ),
        "themes": creator.WECHAT_THEMES,
    }


@app.post("/api/wechat/titles")
async def api_wechat_titles(body: dict = Body(...)):
    titles = await creator.gen_wechat_titles(body.get("topic", ""), body.get("md", ""))
    return {"titles": titles}


@app.post("/api/wechat/write")
async def api_wechat_write(body: dict = Body(...)):
    topic = (body.get("topic") or body.get("input") or "").strip()
    if not topic:
        raise HTTPException(400, "请输入文章选题")
    try:
        md = await creator.write_wechat_article(topic, body.get("notes", ""))
        return {"md": md, "html": creator.render_wechat_html(md, body.get("theme", "emerald"))}
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/remix/analyze")
async def api_remix_analyze(body: dict = Body(...)):
    return await creator.analyze_remix(body.get("image"), body.get("topic", ""))


@app.post("/api/remix/render")
def api_remix_render(body: dict = Body(...)):
    url = creator.render_remix_card(body.get("direction") or {}, body.get("style", "mint"), body.get("ratio", "3:4"))
    return {"ok": True, "image": url}


def _lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("223.5.5.5", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    for iface in ("en0", "en1"):
        try:
            ip = subprocess.check_output(["ipconfig", "getifaddr", iface], text=True, timeout=2).strip()
            if ip:
                return ip
        except Exception:
            continue
    return "127.0.0.1"


_tunnel_proc: subprocess.Popen | None = None
_tunnel_url: str = ""


@app.post("/api/mobile/tunnel")
async def start_mobile_tunnel():
    """免安装开启公网 HTTPS 隧道（利用 macOS 自带 ssh 连接 localhost.run），支持 5G / 跨 Wi-Fi 手机直接访问。"""
    global _tunnel_proc, _tunnel_url
    if _tunnel_proc and _tunnel_proc.poll() is None and _tunnel_url:
        return {"ok": True, "url": _tunnel_url}
    if _tunnel_proc and _tunnel_proc.poll() is None:
        _tunnel_proc.terminate()
    _tunnel_url = ""
    log_file = config.DATA / "tunnel.log"
    log_f = open(log_file, "w")
    _tunnel_proc = subprocess.Popen(
        ["ssh", "-T", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30",
         "-R", "80:127.0.0.1:8787", "nokey@localhost.run"],
        stdout=log_f, stderr=subprocess.STDOUT, start_new_session=True,
    )
    for _ in range(24):
        await asyncio.sleep(0.5)
        txt = log_file.read_text(errors="ignore")
        m = re.search(r"https://[a-z0-9.\-]+\.lhr\.life", txt)
        if m:
            _tunnel_url = m.group(0)
            return {"ok": True, "url": _tunnel_url}
    raise HTTPException(500, "公网隧道连接超时，请优先使用同一 Wi-Fi 局域网地址访问")


@app.get("/api/mobile")
def api_mobile():
    ip = _lan_ip()
    alive_tunnel = _tunnel_url if (_tunnel_proc and _tunnel_proc.poll() is None) else ""
    return {
        "ip": ip,
        "port": 8787,
        "lan_url": f"http://{ip}:8787",
        "public_url": alive_tunnel,
        "tips": [
            f"同一 Wi-Fi 下：手机浏览器直接打开 http://{ip}:8787 或扫左侧二维码（免注册、秒开）。",
            "不在同一 Wi-Fi / 用 5G 流量：点下方「开启 5G 公网临时链接」，会生成 https 公网地址与二维码。",
            "添加到手机桌面：iPhone Safari 点底部「分享 → 添加到主屏幕」，即可全屏当原生 App 使用。",
        ],
    }


@app.post("/api/warroom/refresh")
async def warroom_refresh():
    script = config.ROOT / "warroom" / "fetch_news.py"
    if not script.exists():
        raise HTTPException(404, "未找到 warroom/fetch_news.py")
    proc = await asyncio.create_subprocess_exec(
        str(config.ROOT / ".venv" / "bin" / "python"), str(script),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    out, err = await proc.communicate()
    if proc.returncode != 0:
        raise HTTPException(500, (err or out).decode(errors="ignore")[-400:])
    return {"ok": True, "msg": "全球情报已刷新"}


# ------------------------------------------------------------------ 羊毛空间
@app.get("/api/deals")
def api_deals(read: int = 0, source: str = "", dtype: str = "", focus: str = "", q: str = ""):
    return deals.query_deals(read=read, source=source, dtype=dtype, focus=focus, q=q)


@app.post("/api/deals/refresh")
async def api_deals_refresh():
    return await deals.refresh()


@app.post("/api/deals/probe_proxy")
async def api_deals_probe_proxy(body: dict = Body(default={})):
    """自动探测本机代理端口或测试指定代理对 4 个羊毛源的连通性。"""
    mode = body.get("mode") or "test"
    proxy = (body.get("proxy") or "").strip()
    if mode == "detect":
        for port in (7890, 7897, 7891, 6152, 1087, 10808, 10809, 8889):
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.35)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    s.close()
                    return {"ok": True, "proxy": f"http://127.0.0.1:{port}", "msg": f"已探测到本机代理端口 {port}"}
                s.close()
            except Exception:
                pass
        return {"ok": False, "proxy": "", "msg": "未探测到常见本机代理端口（7890/7897/6152/1087/10808），请手动填写"}

    # 保存并测试 4 源连通性
    merged = config.deep_merge(db.load_settings(), {"fetch": {"deals_proxy": proxy}})
    db.save_settings(merged)
    config.load(merged)

    targets = {
        "v2ex": "https://www.v2ex.com/api/topics/latest.json",
        "nodeseek": "https://rss.nodeseek.com/",
        "linuxdo": "https://linux.do/latest.json",
        "x": "https://api.fxtwitter.com/OpenAI",
    }
    res = {}
    kw = {"timeout": 9}
    if proxy:
        kw["proxy"] = proxy
    try:
        async with client(**kw) as c:
            async def chk(k: str, u: str):
                t0 = time.time()
                try:
                    r = await c.get(u)
                    res[k] = {"ok": r.status_code == 200, "code": r.status_code, "ms": int((time.time() - t0) * 1000)}
                except Exception as e:
                    res[k] = {"ok": False, "err": str(e)[:80]}
            await asyncio.gather(*(chk(k, u) for k, u in targets.items()))
    except Exception as e:
        return {"ok": False, "proxy": proxy, "msg": f"代理格式或连接错误：{e}", "sources": res}
    ok_n = sum(1 for v in res.values() if v.get("ok"))
    return {"ok": ok_n > 0, "proxy": proxy, "sources": res, "msg": f"连通 {ok_n}/4 个羊毛源"}


@app.post("/api/llm/test")
async def api_llm_test(body: dict = Body(default={})):
    """一键测试当前配置的 AI 模型连通性与延迟。"""
    if body:
        merged = config.deep_merge(db.load_settings(), {"llm": body})
        db.save_settings(merged)
        config.load(merged)
    t0 = time.time()
    try:
        ans = await llm.chat([{"role": "user", "content": "请只回复：OK"}], json_mode=False, temperature=0)
        return {"ok": True, "ms": int((time.time() - t0) * 1000), "model": llm.label(), "reply": ans.strip()[:40]}
    except Exception as e:
        return {"ok": False, "model": llm.label(), "err": str(e)[:200]}


@app.post("/api/deals/{deal_id:path}/read")
def api_deals_read(deal_id: str, body: dict = Body(...)):
    try:
        return deals.set_read(deal_id, bool(body.get("is_read", True)))
    except KeyError:
        raise HTTPException(404)


@app.get("/api/workbench")
def api_workbench():
    """宇宙第一工作台首屏总控聚合：低粉爆文 + 羊毛雷达 + 全球作战台 + 小红书选品 + 资产计数。"""
    # 1) 低粉爆文 Top 4
    burst_rows = db.q(
        "SELECT id, title, source_label, url, heat, score, extra FROM items "
        "WHERE source IN ('xhs','douyin') OR source_label LIKE '%小红书%' OR source_label LIKE '%抖音%' "
        "ORDER BY score DESC, heat DESC LIMIT 4"
    )
    if not burst_rows:
        burst_rows = db.q("SELECT id, title, source_label, url, heat, score, extra FROM items ORDER BY score DESC, heat DESC LIMIT 4")

    # 2) 羊毛雷达 Top 4 未读
    dl = deals.query_deals(read=0)
    top_deals = dl["items"][:4]

    # 3) 全球作战台高危中文情报 Top 4
    wr_events = []
    ev_path = config.ROOT / "warroom" / "events.js"
    if ev_path.exists():
        try:
            txt = ev_path.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"window\.EVENTS\s*=\s*(\[.*?\]);", txt, re.S)
            if m:
                arr = json.loads(m.group(1))
                arr.sort(key=lambda x: (int(x.get("sev", 1)), int(x.get("ts", 0))), reverse=True)
                wr_events = [
                    {"title": e.get("title") or e.get("orig") or "", "sev": e.get("sev", 2),
                     "source": e.get("source", ""), "url": e.get("url", ""), "cat": e.get("cat", "")}
                    for e in arr[:4]
                ]
        except Exception:
            pass

    # 4) 小红书选品 Top 4
    prods = db.q("SELECT id, title, shop, category, price FROM products ORDER BY id DESC LIMIT 4")

    return {
        "burst": burst_rows,
        "deals": top_deals,
        "deals_total": dl["total"],
        "deals_unread": dl["unread"],
        "warroom": wr_events,
        "products": prods,
        "counts": {
            "drafts": db.one("SELECT COUNT(*) n FROM rewrites")["n"],
            "review": db.one("SELECT COUNT(*) n FROM jobs WHERE status='review'")["n"],
            "starred": db.one("SELECT COUNT(*) n FROM items WHERE status='starred'")["n"],
            "products": db.one("SELECT COUNT(*) n FROM products")["n"],
        },
    }


# ------------------------------------------------------------------ 推送中枢（微信/飞书/钉钉/TG）
@app.get("/api/notify")
def api_notify_get():
    title, body = notify.build_briefing()
    return {"cfg": notify.get_cfg(), "preview_title": title, "preview_body": body, "logs": notify.get_logs()}


@app.post("/api/notify")
def api_notify_save(body: dict = Body(...)):
    return {"ok": True, "cfg": notify.save_cfg(body)}


@app.post("/api/notify/test")
async def api_notify_test(body: dict = Body(default={})):
    if body:
        notify.save_cfg(body)
    title, md = notify.build_briefing()
    return await notify.send_message(title, md)


# ------------------------------------------------------------------ 对标博主 / 竞品雷达
def _extract_hooks(samples: list[str]) -> list[str]:
    hooks = []
    joined = " ".join(samples)
    rules = [
        (r"\d+[个条招步天万%]", "数字量化锚点"),
        (r"(别再|千万别|后悔|避坑|劝退|真相)", "反常识/避坑情绪"),
        (r"(亲测|实测|保姆级|手把手|零基础|全攻略)", "保姆级实操承诺"),
        (r"(普通人|打工人|宝妈|学生|副业|搞钱|变现)", "精准人群身份代入"),
        (r"(免费|白嫖|神器|工具|效率|省钱|低成本)", "高价值工具/省钱利益"),
        (r"[\?？!！]", "强情绪标点钩子"),
    ]
    for pat, label in rules:
        if re.search(pat, joined):
            hooks.append(label)
    return hooks or ["观点犀利直给", "结构清晰易收藏"]


@app.get("/api/competitors")
def api_competitors_list():
    rows = db.q("SELECT * FROM competitors ORDER BY id DESC")
    if not rows:
        seeds = [
            ("AI 效率工具博主（示例模板）", "小红书", "", "AI / 效率工具",
             ["数字量化锚点", "高价值工具/省钱利益", "保姆级实操承诺"],
             ["别再花冤枉钱！这 5 个免费 AI 神器直接替你省 3 小时", "普通人用 Claude 搭个人工作台，零基础保姆级攻略", "亲测一周！用这套提示词模板，写作效率翻 4 倍"],
             "短句强钩子 + 数字清单 + 零门槛实操感，结尾引导收藏点赞。"),
            ("独立开发者 / 出海变现（示例模板）", "X", "", "独立开发 / SaaS",
             ["数字量化锚点", "反常识/避坑情绪", "精准人群身份代入"],
             ["一个人用 14 天做出月入 $3,000 的小工具，拆解 3 个反常识细节", "千万别先写代码！我验证需求的 4 步极简清单"],
             "第一人称实战复盘 + 真实数字 + 反直觉结论，克制不油腻。"),
        ]
        now = time.time()
        for name, plat, url, niche, hooks, samples, prompt in seeds:
            db.exe(
                "INSERT INTO competitors(name,platform,handle_url,niche,hooks,samples,style_prompt,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (name, plat, url, niche, db.dumps(hooks), db.dumps(samples), prompt, now),
            )
        rows = db.q("SELECT * FROM competitors ORDER BY id DESC")
    return rows


@app.post("/api/competitors")
def api_competitors_add(body: dict = Body(...)):
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "请输入对标博主名称")
    samples = [s.strip() for s in (body.get("samples") or "").splitlines() if s.strip()][:12]
    hooks = _extract_hooks(samples)
    style = (body.get("style_prompt") or "").strip() or f"模仿「{name}」的爆款表达：融合 {'、'.join(hooks[:3])}，开头 15 字内直击痛点，正文分段利落。"
    cid = db.exe(
        "INSERT INTO competitors(name,platform,handle_url,niche,hooks,samples,style_prompt,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (name, body.get("platform") or "小红书", (body.get("handle_url") or "").strip(),
         (body.get("niche") or "").strip(), db.dumps(hooks), db.dumps(samples), style, time.time()),
    )
    return db.one("SELECT * FROM competitors WHERE id=?", (cid,))


@app.delete("/api/competitors/{cid}")
def api_competitors_del(cid: int):
    db.exe("DELETE FROM competitors WHERE id=?", (cid,))
    return {"ok": True}


@app.post("/api/competitors/{cid}/mimic")
async def api_competitors_mimic(cid: int, body: dict = Body(...)):
    comp = db.one("SELECT * FROM competitors WHERE id=?", (cid,))
    if not comp:
        raise HTTPException(404, "未找到该对标博主")
    topic = (body.get("topic") or body.get("input") or "").strip()
    if not topic:
        raise HTTPException(400, "请输入你的新选题")
    hooks = comp.get("hooks") or []
    samples = comp.get("samples") or []
    if llm.has_key() or llm.local_cli_agent():
        try:
            prompt = (
                f"你是爆款内容拆解专家。请严格模仿对标博主「{comp['name']}」（平台：{comp['platform']}，赛道：{comp['niche']}）的风格写一篇新爆款。\n"
                f"博主特征：{comp['style_prompt']}\n"
                f"参考爆款标题：\n" + "\n".join(f"- {s}" for s in samples[:5]) + "\n\n"
                f"新选题：{topic}\n"
                "严格返回 JSON：{\"titles\": [\"3个高点击备选标题\"], \"body\": \"完整正文（带分段与行动引导）\", \"why\": \"套用了哪些爆款公式\"}"
            )
            raw = await llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=0.7)
            return llm.parse_json(raw)
        except Exception:
            pass
    # 无 Key / 限流时提供立即可用的结构化模板引擎（不报错）
    t1 = f"别再盲目试错了！关于「{topic}」的 3 个实战关键点（附避坑清单）"
    t2 = f"亲测有效！普通人做「{topic}」的保姆级流程，看完直接省 3 小时"
    t3 = f"拆解了 10 个案例才懂：「{topic}」真正拉开差距的其实是这 1 步"
    body_txt = (
        f"很多人做「{topic}」一直没起色，不是不够努力，而是第一步方向就偏了。\n\n"
        f"结合「{comp['name']}」高频爆款结构（{' · '.join(hooks[:3])}），给你拆成 3 步直接抄作业：\n\n"
        f"01｜先定核心痛点\n不要一上来堆功能，先说清能帮读者省多少时间/钱。\n\n"
        f"02｜给出可验证结果\n用具体数字或对比案例，把抽象优势变成一眼可见的爽点。\n\n"
        f"03｜极简行动清单\n把步骤压缩到 3 步以内，让人看完立刻想收藏照做。\n\n"
        f"觉得有用先点个收藏，评论区留「{topic[:8]}」我把整理好的清单发你。"
    )
    return {"titles": [t1, t2, t3], "body": body_txt, "why": f"已套用「{comp['name']}」的 {' + '.join(hooks[:3])} 爆款公式（配置自定义 LLM Key 后可深度自由创作）"}


# ------------------------------------------------------------------ 账号复盘 & 爆款数据看板
@app.get("/api/analytics")
def api_analytics():
    posts = db.q("SELECT * FROM posts ORDER BY posted_at DESC")
    total_posts = len(posts)
    total_views = sum(int(p.get("views") or 0) for p in posts)
    total_likes = sum(int(p.get("likes") or 0) for p in posts)
    eng_rate = round((total_likes / total_views * 100), 2) if total_views > 0 else 0.0

    by_plat: dict[str, dict] = {}
    by_cat: dict[str, dict] = {}
    by_hour: dict[int, int] = {h: 0 for h in range(24)}
    for p in posts:
        pl = p.get("platform") or "其他"
        ca = p.get("category") or "未分类"
        v, lk = int(p.get("views") or 0), int(p.get("likes") or 0)
        for bucket, key in ((by_plat, pl), (by_cat, ca)):
            b = bucket.setdefault(key, {"name": key, "count": 0, "views": 0, "likes": 0})
            b["count"] += 1; b["views"] += v; b["likes"] += lk
        if p.get("posted_at"):
            hr = time.localtime(float(p["posted_at"])).tm_hour
            by_hour[hr] += max(1, v)

    plat_list = sorted(by_plat.values(), key=lambda x: (x["views"], x["count"]), reverse=True)
    cat_list = sorted(by_cat.values(), key=lambda x: (x["views"], x["count"]), reverse=True)
    top_posts = sorted(posts, key=lambda x: (int(x.get("views") or 0), int(x.get("likes") or 0)), reverse=True)[:6]
    best_hour = max(by_hour.items(), key=lambda kv: kv[1])[0] if total_posts else 20

    insights = []
    if total_posts == 0:
        insights.append("还没有已发布记录：在「今日选题」或下方点「登记新发帖」，系统会自动算出你的最佳赛道与发布时段。")
    else:
        if plat_list:
            insights.append(f"主力出爆平台：**{plat_list[0]['name']}**（已发 {plat_list[0]['count']} 条，累计播放 {plat_list[0]['views']}）")
        if cat_list:
            insights.append(f"最吃香内容分类：**{cat_list[0]['name']}**（平均单条互动最高，建议保持 50% 以上配比）")
        insights.append(f"历史高流量黄金发布时段：**{best_hour:02d}:00 - {(best_hour + 1) % 24:02d}:00**")
        if eng_rate > 0:
            insights.append(f"整体赞播比：**{eng_rate}%**（高于 3% 即为优质互动内容）")

    return {
        "total_posts": total_posts,
        "total_views": total_views,
        "total_likes": total_likes,
        "eng_rate": eng_rate,
        "best_hour": best_hour,
        "by_platform": plat_list,
        "by_category": cat_list,
        "top_posts": top_posts,
        "posts": posts[:50],
        "insights": insights,
    }


@app.patch("/api/posts/{pid}")
def api_posts_update(pid: int, body: dict = Body(...)):
    row = db.one("SELECT * FROM posts WHERE id=?", (pid,))
    if not row:
        raise HTTPException(404)
    views = int(body.get("views", row["views"] or 0))
    likes = int(body.get("likes", row["likes"] or 0))
    note = str(body.get("note", row.get("note") or ""))
    db.exe("UPDATE posts SET views=?, likes=?, note=? WHERE id=?", (views, likes, note, pid))
    return {"ok": True}


# ------------------------------------------------------------------ OpenCLI 超级采集引擎
@app.get("/api/opencli/status")
async def api_opencli_status():
    return await opencli_bridge.status()


@app.post("/api/opencli/burst")
async def api_opencli_burst(body: dict = Body(...)):
    q = (body.get("query") or "").strip()
    if not q:
        raise HTTPException(400, "请输入关键词")
    return await opencli_bridge.mine_burst(body.get("platform") or "xiaohongshu", q, int(body.get("limit") or 15))


@app.post("/api/opencli/products")
async def api_opencli_products(body: dict = Body(...)):
    q = (body.get("query") or "虚拟资料").strip()
    return await opencli_bridge.mine_products(body.get("source") or "xianyu", q, int(body.get("limit") or 15))


@app.post("/api/opencli/competitor")
async def api_opencli_competitor(body: dict = Body(...)):
    q = (body.get("query") or "").strip()
    if not q:
        raise HTTPException(400, "请输入博主昵称或关键词")
    return await opencli_bridge.mine_competitor(body.get("platform") or "小红书", q)


@app.post("/api/opencli/media")
async def api_opencli_media(body: dict = Body(...)):
    q = (body.get("query") or "").strip()
    if not q:
        raise HTTPException(400, "请输入 B站 / 小宇宙关键词")
    return await opencli_bridge.fetch_media_seed(body.get("platform") or "bilibili", q)


# ------------------------------------------------------------------ 公众号对标账号库 & 爆款选题库 (913账号 + 905选题)
_BENCH_CACHE: dict | None = None


def _load_bench() -> dict:
    global _BENCH_CACHE
    if _BENCH_CACHE is None:
        p = config.DATA / "wechat_bench.json"
        if p.exists():
            _BENCH_CACHE = json.loads(p.read_text(encoding="utf-8"))
        else:
            _BENCH_CACHE = {"meta": {"cats": [], "themes": [], "patterns": []}, "accounts": [], "topics": []}
    return _BENCH_CACHE


@app.get("/api/bench/accounts")
def api_bench_accounts(cat: str = "", status: str = "", region: str = "", new_only: int = 0,
                       q: str = "", sort: str = "posts_n", page: int = 1, limit: int = 40):
    d = _load_bench()
    accs = d.get("accounts", [])
    ql = (q or "").strip().lower()
    rows = []
    cat_counts: dict[str, int] = {}
    regions: set[str] = set()
    for a in accs:
        c = a.get("cat") or "其他"
        cat_counts[c] = cat_counts.get(c, 0) + 1
        if a.get("region") and a["region"] not in ("—", ",", "，", "-", ""):
            regions.add(a["region"].strip(" ，,"))
        if cat and c != cat:
            continue
        if status and a.get("status") != status:
            continue
        if region and a.get("region") != region:
            continue
        if new_only and not a.get("new"):
            continue
        if ql and ql not in f"{a.get('name', '')} {c} {a.get('sub', '')} {a.get('region', '')}".lower():
            continue
        rows.append(a)
    if sort == "growth":
        rows.sort(key=lambda x: (x.get("growth") or -1, x.get("posts_n") or 0), reverse=True)
    else:
        rows.sort(key=lambda x: (x.get("posts_n") or 0, x.get("growth") or 0), reverse=True)
    total = len(rows)
    start = max(0, (page - 1) * limit)
    return {
        "total": total,
        "all_total": len(accs),
        "ever_count": sum(1 for a in accs if a.get("status") == "ever"),
        "new_count": sum(1 for a in accs if a.get("new")),
        "cats": [{"name": k, "count": cat_counts.get(k, 0)} for k in d.get("meta", {}).get("cats", []) if cat_counts.get(k)],
        "regions": sorted(regions),
        "items": rows[start:start + limit],
        "page": page,
        "limit": limit,
    }


@app.get("/api/bench/topics")
def api_bench_topics(theme: str = "", pattern: str = "", new_only: int = 0,
                     q: str = "", page: int = 1, limit: int = 40):
    d = _load_bench()
    topics = d.get("topics", [])
    ql = (q or "").strip().lower()
    rows = []
    theme_counts: dict[str, int] = {}
    pat_counts: dict[str, int] = {}
    for t in topics:
        th = t.get("theme") or "其他"
        theme_counts[th] = theme_counts.get(th, 0) + 1
        for p in (t.get("patterns") or []):
            pat_counts[p] = pat_counts.get(p, 0) + 1
        if theme and th != theme:
            continue
        if pattern and pattern not in (t.get("patterns") or []):
            continue
        if new_only and not t.get("new"):
            continue
        if ql and ql not in f"{t.get('title', '')} {th} {' '.join(t.get('patterns') or [])}".lower():
            continue
        rows.append(t)
    rows.sort(key=lambda x: (int(x.get("reads_n") or 0), int(x.get("id") or 0)), reverse=True)
    total = len(rows)
    start = max(0, (page - 1) * limit)
    return {
        "total": total,
        "all_total": len(topics),
        "hot_10w": sum(1 for t in topics if int(t.get("reads_n") or 0) >= 100000),
        "themes": [{"name": k, "count": theme_counts.get(k, 0)} for k in d.get("meta", {}).get("themes", []) if theme_counts.get(k)],
        "patterns": [{"name": k, "count": pat_counts.get(k, 0)} for k in d.get("meta", {}).get("patterns", []) if pat_counts.get(k)],
        "items": rows[start:start + limit],
        "page": page,
        "limit": limit,
    }


# ------------------------------------------------------------------ 全屏多平台文章工作台 & 本地媒体库 & 发布日历
import base64

PLATFORM_NAMES = {
    "origin": "原稿", "x": "X", "wechat": "微信公众号", "xhs": "小红书",
    "douyin": "抖音", "zhihu": "知乎", "youtube": "YouTube",
}


def _sync_rewrites_to_articles():
    """把已有的四轨改写草稿自动同步进文章工作台（仅同步尚未导入的 item_id）。"""
    existing = {r["item_id"] for r in db.q("SELECT item_id FROM articles WHERE item_id!=''")}
    rows = db.q(
        "SELECT r.item_id, r.data, r.created_at, i.title, i.image, i.content FROM rewrites r "
        "LEFT JOIN items i ON r.item_id=i.id ORDER BY r.created_at DESC LIMIT 30"
    )
    for r in rows:
        if r["item_id"] in existing:
            continue
        d = r.get("data") if isinstance(r.get("data"), dict) else {}
        title = (d.get("xhs_title") or d.get("hook") or r.get("title") or "未命名文章").strip()[:120]
        variants = {
            "origin": r.get("content") or r.get("title") or "",
            "x": d.get("x_main") or "",
            "xhs": ((d.get("xhs_title") or "") + "\n\n" + (d.get("xhs_body") or "")).strip(),
            "douyin": ((d.get("douyin_title") or "") + "\n\n" + (d.get("douyin_script") or "")).strip(),
            "youtube": ((d.get("yt_title") or "") + "\n\n" + (d.get("yt_desc") or "")).strip(),
        }
        variants = {k: v for k, v in variants.items() if v}
        db.exe(
            "INSERT INTO articles(item_id,title,cover,variants,prev_variants,scheduled_date,status,updated_at) VALUES(?,?,?,?,?,?,?,?)",
            (r["item_id"], title, r.get("image") or "", db.dumps(variants), "{}", "", "draft", r.get("created_at") or time.time()),
        )


@app.get("/api/articles")
def api_articles_list():
    _sync_rewrites_to_articles()
    return db.q("SELECT * FROM articles ORDER BY updated_at DESC")


@app.post("/api/articles")
def api_articles_save(body: dict = Body(...)):
    aid = body.get("id")
    title = (body.get("title") or "未命名文章").strip()[:160]
    cover = (body.get("cover") or "").strip()
    variants = body.get("variants") if isinstance(body.get("variants"), dict) else {}
    sched = (body.get("scheduled_date") or "").strip()
    status = body.get("status") or ("scheduled" if sched else "draft")
    now = time.time()
    if aid:
        db.exe(
            "UPDATE articles SET title=?, cover=?, variants=?, scheduled_date=?, status=?, updated_at=? WHERE id=?",
            (title, cover, db.dumps(variants), sched, status, now, int(aid)),
        )
        return db.one("SELECT * FROM articles WHERE id=?", (int(aid),))
    new_id = db.exe(
        "INSERT INTO articles(item_id,title,cover,variants,prev_variants,scheduled_date,status,updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (body.get("item_id") or "", title, cover, db.dumps(variants), "{}", sched, status, now),
    )
    return db.one("SELECT * FROM articles WHERE id=?", (new_id,))


@app.delete("/api/articles/{aid}")
def api_articles_del(aid: int):
    db.exe("DELETE FROM articles WHERE id=?", (aid,))
    return {"ok": True}


@app.post("/api/articles/{aid}/assist")
async def api_articles_assist(aid: int, body: dict = Body(...)):
    """AI 协助写作 / 生成指定平台变体（自动备份 prev_variants 支持一键撤销）。"""
    art = db.one("SELECT * FROM articles WHERE id=?", (aid,))
    if not art:
        raise HTTPException(404)
    plat = body.get("platform") or "origin"
    instruction = (body.get("instruction") or "润色得更锋利、更有网感").strip()
    cur_variants = dict(art.get("variants") or {})
    # 备份当前版本用于一键撤销
    prev_snap = dict(cur_variants)
    base_text = (body.get("text") or cur_variants.get(plat) or cur_variants.get("origin") or art["title"]).strip()
    plat_name = PLATFORM_NAMES.get(plat, plat)

    new_text = ""
    if llm.has_key() or llm.local_cli_agent():
        try:
            prompt = (
                f"你是顶级自媒体主笔。当前文章标题：《{art['title']}》，目标平台：{plat_name}。\n"
                f"用户指令：{instruction}\n\n"
                f"参考内容：\n{base_text[:2800]}\n\n"
                f"请直接输出修改或改写后的完整【{plat_name}】版本正文（不要输出解释前言，直接给可发布正文）。"
            )
            new_text = (await llm.chat([{"role": "user", "content": prompt}], json_mode=False, temperature=0.72)).strip()
        except Exception:
            new_text = ""

    if not new_text:
        # 免 Key 兜底：按平台特性做结构化适配，保证点击永远有可用产出
        if plat == "x":
            new_text = f"1/ {art['title']}\n\n{base_text[:240]}\n\n核心结论：少即是多，把重复动作交给自动化工作台。"
        elif plat == "xhs":
            new_text = f"🔥 {art['title']}\n\n家人们谁懂啊！实测完真的相见恨晚👇\n\n✅ 核心亮点：\n{base_text[:320]}\n\n💡 建议先收藏，回头慢慢抄作业！\n#效率工具 #AI实战 #干货分享"
        elif plat == "douyin":
            new_text = f"【前3秒钩子】别划走！关于「{art['title']}」，90%的人都没搞懂这一点！\n\n【核心干货】\n{base_text[:300]}\n\n【结尾引导】觉得有用点个赞，评论区扣「资料」我发你。"
        elif plat == "wechat":
            new_text = f"# {art['title']}\n\n> 导语：花 3 分钟看完这篇拆解，帮你少走半年弯路。\n\n## 01 核心拆解\n{base_text}\n\n## 02 实操建议\n把上述要点直接落地到你的日常工作流里，效果立竿见影。\n\n---\n如果这篇内容对你有启发，欢迎点个「赞」和「在看」。"
        elif plat == "zhihu":
            new_text = f"谢邀。直接给结论：关于「{art['title']}」，最关键的是抓住底层逻辑。\n\n{base_text}\n\n以上是实操复盘，希望对你有帮助。"
        else:
            new_text = f"{base_text}\n\n（已按「{instruction}」结构化优化；在系统设置填入 Muse/Gemini/DeepSeek API Key 可开启深度 AI 改写）"

    cur_variants[plat] = new_text
    db.exe(
        "UPDATE articles SET variants=?, prev_variants=?, updated_at=? WHERE id=?",
        (db.dumps(cur_variants), db.dumps(prev_snap), time.time(), aid),
    )
    return db.one("SELECT * FROM articles WHERE id=?", (aid,))


@app.post("/api/articles/{aid}/undo")
def api_articles_undo(aid: int):
    art = db.one("SELECT * FROM articles WHERE id=?", (aid,))
    if not art:
        raise HTTPException(404)
    prev = art.get("prev_variants") or {}
    if not prev:
        raise HTTPException(400, "没有可撤销的 AI 修改记录")
    db.exe("UPDATE articles SET variants=?, prev_variants='{}', updated_at=? WHERE id=?", (db.dumps(prev), time.time(), aid))
    return db.one("SELECT * FROM articles WHERE id=?", (aid,))


@app.post("/api/articles/{aid}/refine_selection")
async def api_articles_refine_selection(aid: int, body: dict = Body(...)):
    """局部精修选中段落（返回修改前后对照，由用户确认后替换）。"""
    sel = (body.get("selection") or "").strip()
    if not sel:
        raise HTTPException(400, "请先在正文中用鼠标选中一段文字")
    instruction = (body.get("instruction") or "改得更锋利、去 AI 味、更有网感").strip()
    plat_name = PLATFORM_NAMES.get(body.get("platform") or "origin", "文章")
    after = ""
    if llm.has_key() or llm.local_cli_agent():
        try:
            prompt = (
                f"请只改写以下选中的【{plat_name}】段落，不要输出任何前言或解释，直接输出改写后的段落文本。\n"
                f"修改要求：{instruction}\n\n原段落：\n{sel[:1800]}"
            )
            after = (await llm.chat([{"role": "user", "content": prompt}], json_mode=False, temperature=0.7)).strip()
        except Exception:
            after = ""
    if not after:
        after = re.sub(r"(总而言之|综上所述|值得注意的是|显而易见|不难发现|与此同时)[，,：:]?", "", sel).strip() or sel
    return {"before": sel, "after": after, "engine": llm.label()}


@app.post("/api/media/upload")
def api_media_upload(body: dict = Body(...)):
    """接收前端 Ctrl+V 粘贴的 base64 图片，保存到 data/media/ 返回本地 URL。"""
    data_url = (body.get("data_url") or "").strip()
    m = re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", data_url, re.S)
    if not m:
        raise HTTPException(400, "无效的图片数据")
    ext = "jpg" if m.group(1) == "jpeg" else m.group(1)
    raw = base64.b64decode(m.group(2))
    name = f"paste_{int(time.time())}_{hashlib.md5(raw).hexdigest()[:8]}.{ext}"
    (config.MEDIA / name).write_bytes(raw)
    return {"ok": True, "url": f"/files/media/{name}", "name": name}


@app.get("/api/media/list")
def api_media_list():
    """返回本地媒体库所有已存图片（支持在文章封面直接点选复用）。"""
    out = []
    exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    for folder, prefix in ((config.MEDIA, "/files/media/"), (config.OUTPUT, "/files/output/")):
        if not folder.exists():
            continue
        for p in folder.rglob("*"):
            if p.is_file() and p.suffix.lower() in exts:
                rel = p.relative_to(folder).as_posix()
                out.append({"name": p.name, "url": prefix + rel, "mtime": p.stat().st_mtime})
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out[:60]


# ------------------------------------------------------------------ 7 套爆款写作骨架 (WeWrite 同款)
WRITING_FRAMEWORKS = [
    {"id": "pain", "name": "痛点反转", "tag": "高共鸣", "desc": "扎心痛点切入 → 揭穿常见误区 → 3步极简解法 → 反转金句结尾",
     "tpl": "# 别再盲目试错了！关于「{topic}」的真相\n\n> 很多人做「{topic}」花了几倍时间却没结果，问题往往出在第一步。\n\n## 01 为什么你越努力越无效？\n（写一个读者每天都会遇到的真实卡点场景）\n\n## 02 真正拉开差距的 3 个关键动作\n1. **先砍掉伪需求**：只保留直接产生结果的 20% 动作。\n2. **用数据代替感觉**：每次复盘只盯核心转化指标。\n3. **把重复流程自动化**：建立固定工作流，每天省下 2 小时。\n\n## 03 写在最后\n==方向对了，慢就是快。==\n\n觉得有启发，点个「赞」和「在看」，评论区聊聊你在「{topic}」遇到的最大卡点。"},
    {"id": "list", "name": "亲测清单", "tag": "高收藏", "desc": "数字结果承诺 → 分点实操清单 → 避坑小贴士 → 收藏引导",
     "tpl": "# 亲测有效！搞定「{topic}」的 5 个核心清单（建议收藏）\n\n> 实测整理，删掉所有废话，照着做直接省一半时间。\n\n## 01 清单第一项：明确最低可行目标\n（写清具体标准与耗时）\n\n## 02 清单第二项：挑对趁手工具\n（列出 2-3 个亲测好用的免费/低成本工具）\n\n## 03 清单第三项：建立每日 30 分钟最小闭环\n（拆解成 1-2-3 步，让新手零阻力上手）\n\n## 04 避坑提醒\n- 别一上来追求完美，先跑通第一版。\n- 别盲目囤资料，用起来才值钱。\n\n---\n建议先点收藏，回头慢慢抄作业。"},
    {"id": "story", "name": "故事复盘", "tag": "高信任", "desc": "低谷/冲突开场 → 转折点 → 真实数据复盘 → 普通人可复制的方法",
     "tpl": "# 折腾了 30 天「{topic}」，我终于跑通了最小闭环\n\n> 不画大饼，只讲真实踩过的坑和亲测有用的 3 步。\n\n## 01 一开始我也踩了所有坑\n（交代起点背景、当时最焦虑的瞬间）\n\n## 02 转折点发生在这 1 个改变\n（讲清你做对了哪一件具体的事，数据怎么变化的）\n\n## 03 普通人可以直接复制的 3 条经验\n1. 先小步验证，再放大投入。\n2. 记录每一次反馈，沉淀成自己的模板。\n3. 保持稳定输出，比偶尔爆发更重要。\n\n---\n如果你也在做「{topic}」，欢迎留言交流。"},
    {"id": "hot", "name": "热点深评", "tag": "高转发", "desc": "事件 3 句话速览 → 3 层深挖影响 → 对普通人的机会清单",
     "tpl": "# 刚刚爆发！「{topic}」背后，普通人最该看懂的 3 个信号\n\n> 热闹看完了，真正影响你接下来半年的是这三件事。\n\n## 01 发生了什么？（30 秒速览）\n（用最直白的话讲清来龙去脉，不堆术语）\n\n## 02 为什么这件事值得高度重视？\n- **对行业**：旧规则正在被重写。\n- **对创作者/职场人**：门槛被进一步拉低，执行速度成核心壁垒。\n\n## 03 普通人现在就能抓住的 2 个机会\n1. 抢先用新工具做出第一批案例。\n2. 把复杂变化翻译成通俗干货，吃第一波信息差流量。"},
    {"id": "pitfall", "name": "避坑指南", "tag": "高点击", "desc": "劝退/警告钩子 → 3 个隐形大坑 → 正确替代方案",
     "tpl": "# 劝退警告！做「{topic}」千万别踩这 3 个大坑\n\n> 宁可慢三天，也别在错误的方向上狂奔三个月。\n\n## 01 第一个坑：只看不练，陷入工具焦虑\n（解释为什么这会消耗掉所有热情，给出替代做法）\n\n## 02 第二个坑：盲目照搬头部大号\n（大号靠势能，小号靠精准痛点与差异化）\n\n## 03 第三个坑：没有复盘闭环\n（发完就不管，永远不知道哪条真正起量）\n\n==避开这 3 个坑，你已经赢过 80% 的人了。=="},
    {"id": "compare", "name": "对比横评", "tag": "高转化", "desc": "选型纠结切入 → 核心维度横评 → 不同人群一句话推荐",
     "tpl": "# 实测对比！「{topic}」到底怎么选才不花冤枉钱？\n\n> 花了一周把主流方案全测了一遍，直接给结论。\n\n## 01 核心维度对比\n1. **上手成本**：方案 A 极简开箱即用，方案 B 适合折腾党。\n2. **性价比**：预算有限优先免费/开源组合。\n3. **长期稳定性**：看生态与更新频率。\n\n## 02 不同人群直接抄答案\n- **新手/追求省心**：直接选方案 A。\n- **进阶/重度高频**：方案 B + 自动化工作流。"},
    {"id": "insight", "name": "认知颠覆", "tag": "高点赞", "desc": "反常识暴论开场 → 拆解底层逻辑 → 真实案例佐证 → 行动金句",
     "tpl": "# 一个反常识的真相：关于「{topic}」，90% 的人都想反了\n\n> 决定上限的从来不是努力程度，而是你底层的认知模型。\n\n## 01 大多数人的默认假设错在哪？\n（精准指出习以为常的误区）\n\n## 02 换个视角看底层逻辑\n（用一句通俗比喻把本质讲透）\n\n## 03 看完这篇，今天就能改的一件事\n==认知升级如果不落到具体动作上，就只是情绪按摩。=="},
]


@app.get("/api/frameworks")
def api_frameworks():
    return WRITING_FRAMEWORKS


@app.post("/api/frameworks/draft")
async def api_frameworks_draft(body: dict = Body(...)):
    fid = body.get("framework_id") or "pain"
    topic = (body.get("topic") or "AI 效率工作台").strip()
    fw = next((x for x in WRITING_FRAMEWORKS if x["id"] == fid), WRITING_FRAMEWORKS[0])
    md = ""
    if llm.has_key() or llm.local_cli_agent():
        try:
            prompt = (
                f"请严格按照「{fw['name']}」爆款写作骨架（{fw['desc']}），围绕主题「{topic}」写一篇 1200 字左右的高质量公众号/自媒体干货文章。\n"
                "要求：使用 Markdown（# 主标题、> 导语、## 01 / ## 02 编号小节、==高亮金句==），避免空洞套话，多给具体数字与可落地步骤。"
            )
            md = (await llm.chat([{"role": "user", "content": prompt}], json_mode=False, temperature=0.75)).strip()
        except Exception:
            md = ""
    if not md:
        md = fw["tpl"].format(topic=topic)
    return {"ok": True, "framework": fw["name"], "md": md}


# ------------------------------------------------------------------ 标题点击率 4 维诊断打分器
@app.post("/api/title/diagnose")
async def api_title_diagnose(body: dict = Body(...)):
    t = (body.get("title") or "").strip()
    if not t:
        raise HTTPException(400, "请输入要诊断的标题")
    length = len(t)
    s_num = 25 if re.search(r"\d+", t) else 10
    s_emo = 25 if re.search(r"(别再|千万别|后悔|真相|绝了|封神|暴涨|劝退|必看|免费|白嫖|省|翻倍|离谱|终于|亲测)", t) else 12
    s_aud = 25 if re.search(r"(普通人|打工人|新手|零基础|宝妈|学生|职场|副业|老板|创作者|程序员|30岁|35岁|40岁|45岁)", t) else 12
    s_cur = 25 if (re.search(r"[\?？!！：:]", t) or re.search(r"(为什么|怎么|如何|竟然|原来|其实|背后|秘密|清单|攻略)", t)) else 13
    len_pen = 0 if 12 <= length <= 32 else -6
    total = max(35, min(98, s_num + s_emo + s_aud + s_cur + len_pen))

    tips = []
    if s_num < 20:
        tips.append("缺少数字锚点：加入具体数字（如「3步」「5个」「省2小时」「10万+」）点击率通常提升 30%+")
    if s_emo < 20:
        tips.append("情绪张力偏平：可加入反常识/避坑/亲测利益词（如「别再」「亲测」「白嫖」「避坑」）")
    if s_aud < 20:
        tips.append("人群代入感弱：点明目标人群（如「普通人」「打工人」「新手」），让读者觉得“这就是写给我的”")
    if s_cur < 20:
        tips.append("缺少悬念钩子：用冒号/问号制造信息差（如「真正拉开差距的其实是这 1 步」）")
    if len_pen < 0:
        tips.append(f"当前字数 {length} 字，建议控制在 14~28 字，手机端两行内完整展示不截断")
    if not tips:
        tips.append("标题结构非常扎实！4 维钩子齐全，可以直接发。")

    rewrites = [
        f"别再走弯路了！普通人搞定「{t[:14]}」的 3 个亲测核心动作",
        f"实测有效：{t[:18]}，看完直接省下 80% 试错时间（附清单）",
        f"为什么 90% 的人都没做好「{t[:14]}」？真正关键的其实是这 1 步",
    ]
    return {
        "title": t, "total": total,
        "dims": [
            {"name": "数字锚点", "score": s_num, "max": 25},
            {"name": "情绪张力", "score": s_emo, "max": 25},
            {"name": "人群代入", "score": s_aud, "max": 25},
            {"name": "悬念反差", "score": s_cur, "max": 25},
        ],
        "tips": tips, "rewrites": rewrites,
    }


# ------------------------------------------------------------------ 微信公众号草稿箱一键直推
@app.post("/api/wechat/push_draft")
async def api_wechat_push_draft(body: dict = Body(...)):
    mp = config.get().get("wechat_mp") or {}
    appid = (body.get("appid") or mp.get("appid") or "").strip()
    secret = (body.get("appsecret") or mp.get("appsecret") or "").strip()
    if not appid or not secret:
        raise HTTPException(400, "请先在「系统设置 → 微信公众号直推」填入 AppID 和 AppSecret")
    title = (body.get("title") or "未命名文章").strip()[:64]
    html = (body.get("html") or "").strip()
    digest = (body.get("digest") or strip_html(html)[:100]).strip()[:120]
    if not html:
        raise HTTPException(400, "文章正文 HTML 不能为空")

    async with client(timeout=20) as c:
        # 1) 获取 access_token
        tr = await c.get(
            "https://api.weixin.qq.com/cgi-bin/token",
            params={"grant_type": "client_credential", "appid": appid, "secret": secret},
        )
        tj = tr.json()
        token = tj.get("access_token")
        if not token:
            raise HTTPException(400, f"获取微信 access_token 失败：{tj.get('errmsg', tj)}（请确认已将本机公网 IP 加入微信公众平台白名单）")

        # 2) 准备封面图并上传永久素材拿到 thumb_media_id
        cov_bytes = None
        cov_url = (body.get("cover") or "").strip()
        if cov_url.startswith("/files/"):
            p = config.DATA / cov_url[len("/files/"):]
            if p.exists():
                cov_bytes = p.read_bytes()
        elif cov_url.startswith("http"):
            try:
                ir = await c.get(cov_url)
                if ir.status_code == 200:
                    cov_bytes = ir.content
            except Exception:
                pass
        if not cov_bytes:
            # 自动生成一张 900x383 简洁科技感默认头图 PNG
            import io
            from PIL import Image, ImageDraw
            im = Image.new("RGB", (900, 383), (10, 18, 36))
            dr = ImageDraw.Draw(im)
            dr.rectangle([0, 0, 900, 8], fill=(0, 229, 255))
            dr.rectangle([48, 320, 140, 326], fill=(16, 245, 160))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=88)
            cov_bytes = buf.getvalue()

        up = await c.post(
            f"https://api.weixin.qq.com/cgi-bin/material/add_material?access_token={token}&type=image",
            files={"media": ("cover.jpg", cov_bytes, "image/jpeg")},
        )
        uj = up.json()
        thumb_id = uj.get("media_id")
        if not thumb_id:
            raise HTTPException(400, f"上传公众号封面失败：{uj.get('errmsg', uj)}")

        # 3) 推送到草稿箱
        dr_resp = await c.post(
            f"https://api.weixin.qq.com/cgi-bin/draft/add?access_token={token}",
            content=json.dumps({
                "articles": [{
                    "title": title, "author": (config.get().get("persona") or {}).get("name") or "TrendOS",
                    "digest": digest, "content": html, "thumb_media_id": thumb_id,
                    "need_open_comment": 1, "only_fans_can_comment": 0,
                }]
            }, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        dj = dr_resp.json()
        if not dj.get("media_id"):
            raise HTTPException(400, f"推送草稿箱失败：{dj.get('errmsg', dj)}")
        return {"ok": True, "media_id": dj["media_id"], "msg": "已成功推送到微信公众号草稿箱！"}


# ------------------------------------------------------------------ 一键生成全平台发布包 (One-Click Publish Pack)
@app.post("/api/publish_pack")
async def api_publish_pack(body: dict = Body(...)):
    """借鉴 md2 + guizang-social-card-skill：输入一个主题/链接，Codex 一次生成
    公众号长文 + 小红书正文 + 5 张多图卡片脚本 + X 帖 + 抖音口播 + 评论区置顶引流话术，并自动入库文章工作台。"""
    topic = (body.get("topic") or body.get("input") or "").strip()
    if not topic:
        raise HTTPException(400, "请输入选题或粘贴链接")
    context = (body.get("context") or "").strip()

    # 如果输入的是 URL，用类 Firecrawl 干净正文提取引擎抓取无损 Markdown
    if re.match(r"^https?://", topic, re.I) and not context:
        try:
            rd = await reader.fetch_clean_markdown(topic)
            if rd.get("markdown"):
                context = rd["markdown"][:2600]
                if rd.get("title"):
                    topic = rd["title"]
        except Exception:
            pass

    prompt = (
        f"你是顶级全平台自媒体主笔。围绕主题「{topic}」"
        + (f"\n参考素材：{context[:1800]}\n" if context else "\n")
        + "一次性生成一套可直接发布的全平台内容包，要求真人实操口吻、多给具体数字和细节、严禁空洞套话。\n"
        "严格返回 JSON 对象，包含以下字段：\n"
        "{\n"
        "  \"title\": \"高点击主标题（16-26字，含数字或反差钩子）\",\n"
        "  \"wechat\": \"800-1200字公众号Markdown长文（含 # 主标题、> 导语、## 01/02/03 编号小节、==金句高亮==）\",\n"
        "  \"xhs\": \"300字小红书种草/干货正文（带分段与4个精准标签）\",\n"
        "  \"x\": \"240字以内X(Twitter)犀利短帖（1/ 2/ 3/ 结构，无废话）\",\n"
        "  \"douyin\": \"60秒抖音口播稿（【前3秒钩子】+【核心干货】+【结尾互动】）\",\n"
        "  \"comment_hook\": \"评论区置顶引流/互动神话术（50字内）\",\n"
        "  \"slides\": [{\"title\": \"第1页封面大标题\", \"body\": \"副标题\"}, {\"title\": \"要点1\", \"body\": \"80字内干货\"}, {\"title\": \"要点2\", \"body\": \"80字内干货\"}, {\"title\": \"要点3\", \"body\": \"80字内干货\"}, {\"title\": \"总结行动\", \"body\": \"点赞收藏引导\"}]\n"
        "}"
    )

    data = None
    if llm.has_key() or llm.local_cli_agent():
        try:
            raw = await llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=0.72)
            data = llm.parse_json(raw)
        except Exception:
            data = None

    if not isinstance(data, dict) or not data.get("wechat"):
        data = {
            "title": f"普通人搞定「{topic[:18]}」的 3 个亲测关键动作（附清单）",
            "wechat": f"# 普通人搞定「{topic[:18]}」的 3 个亲测关键动作\n\n> 实测整理，删掉所有废话，帮你直接省下 80% 试错时间。\n\n## 01 为什么大多数人第一步就走偏了？\n围绕「{topic}」，很多人把时间花在收集资料上，却迟迟没有跑通最小闭环。\n\n## 02 直接照抄的 3 步实操清单\n1. **锁定单一高价值痛点**：一次只解决一个具体问题。\n2. **用工具把重复工作自动化**：把 2 小时的活压到 10 分钟。\n3. **发出去拿真实反馈再迭代**：==完成比完美值钱十倍。==\n\n## 03 写在最后\n觉得有用先点个「赞」和「在看」，评论区聊聊你现在的进度。",
            "xhs": f"🔥 亲测有效！搞定「{topic[:18]}」的保姆级 3 步清单👇\n\n1️⃣ 先定最小可行目标，别追求一步到位\n2️⃣ 把重复流程交给自动化工作台，每天省 2 小时\n3️⃣ 坚持复盘数据，放大高互动选题\n\n💡 建议先收藏，回头慢慢抄作业！\n#效率工具 #AI实战 #干货分享 #个人成长",
            "x": f"1/ 折腾完「{topic[:28]}」，总结出最核心的 3 条：\n- 砍掉 80% 伪需求，只留直达结果的动作\n- 用工具固化工作流，减少意志力消耗\n- 快速发布拿真实数据反馈，别在草稿箱里内耗",
            "douyin": f"【前3秒钩子】别划走！关于「{topic[:18]}」，90% 的人都踩了第一个坑！\n\n【核心干货】其实只需要 3 步：第一，先跑最小闭环；第二，把重复活自动化；第三，看数据复盘放大。\n\n【结尾互动】觉得有用点个赞，评论区扣「清单」我发你。",
            "comment_hook": f"完整实操清单和工具我都整理好了，评论区扣「{topic[:6]}」发你一份👇",
            "slides": [
                {"title": f"搞定「{topic[:16]}」的 3 步实战清单", "body": "删掉废话 · 亲测有效 · 建议收藏 →"},
                {"title": "01｜先砍掉 80% 伪需求", "body": "不要一上来堆工具、囤教程，先锁定一个今天就能验证结果的具体痛点。"},
                {"title": "02｜把重复流程自动化", "body": "选题、改写、排版、出图跑成固定流水线，把精力全留给观点和细节。"},
                {"title": "03｜用数据复盘代替瞎猜", "body": "发完看赞播比和收藏率，高转化的标题句式和赛道直接复用放大。"},
                {"title": "总结：立刻收藏照做", "body": "完成比完美值钱十倍。点赞收藏不迷路，评论区交流你的实操心得！"},
            ],
        }

    title = (data.get("title") or topic)[:140]
    slides = data.get("slides") if isinstance(data.get("slides"), list) else []
    variants = {
        "origin": context or topic,
        "wechat": data.get("wechat") or "",
        "xhs": (data.get("xhs") or "") + (f"\n\n【评论区置顶话术】\n{data.get('comment_hook')}" if data.get("comment_hook") else ""),
        "x": data.get("x") or "",
        "douyin": data.get("douyin") or "",
        "_slides": slides,
    }
    aid = db.exe(
        "INSERT INTO articles(item_id,title,cover,variants,prev_variants,scheduled_date,status,updated_at) VALUES('',?,'',?,'{}','', 'draft',?)",
        (title, db.dumps(variants), time.time()),
    )
    art = db.one("SELECT * FROM articles WHERE id=?", (aid,))
    return {"ok": True, "article": art, "engine": llm.label()}


# ------------------------------------------------------------------ 后端号池管理 / AI 生图 / 模板中心 / 提示词库 / 灵感 / 素材与创作记录
@app.get("/api/backends")
def api_backends_list():
    has_oc = bool(opencli_bridge.find_bin())
    return {
        "providers": creator_hub.QUICK_PROVIDERS,
        "text_backends": creator_hub.list_backends("text", mask=True),
        "image_backends": creator_hub.list_backends("image", mask=True),
        "harness": {
            "codex": bool(llm.local_cli_agent()),
            "codex_path": (llm.local_cli_agent() or ("", ""))[1],
            "opencli": has_oc,
            "active_llm": llm.label(),
        },
    }


@app.post("/api/backends")
def api_backends_save(body: dict = Body(default={})):
    try:
        saved = creator_hub.save_backend(body)
        return {"ok": True, "backend": {**saved, "api_key": "***"}}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/backends/scan_local")
async def api_backends_scan_local():
    found = await creator_hub.scan_local_pools()
    return {"ok": True, "found": found}


@app.post("/api/backends/models")
async def api_backends_models(body: dict = Body(default={})):
    base_url = (body.get("base_url") or "").strip()
    api_key = (body.get("api_key") or "").strip()
    bid = body.get("id")
    if bid and (not api_key or "****" in api_key):
        old = db.one("SELECT api_key FROM ai_backends WHERE id=?", (int(bid),))
        if old:
            api_key = old.get("api_key") or ""
    models = await creator_hub.fetch_remote_models(base_url, api_key)
    return {"ok": bool(models), "models": models}


@app.post("/api/backends/{bid}/activate")
def api_backends_activate(bid: int):
    try:
        creator_hub.activate_backend(bid)
        return {"ok": True, "active_llm": llm.label()}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/backends/{bid}/ping")
async def api_backends_ping(bid: int):
    try:
        return await creator_hub.ping_backend(bid)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.delete("/api/backends/{bid}")
def api_backends_delete(bid: int):
    creator_hub.delete_backend(bid)
    return {"ok": True}


@app.post("/api/image/generate")
async def api_image_generate(body: dict = Body(default={})):
    prompt = (body.get("prompt") or "").strip()
    ratio = (body.get("ratio") or "16:9").strip()
    style = (body.get("style") or "holo").strip()
    bid = body.get("backend_id")
    try:
        return await creator_hub.generate_image(prompt, ratio=ratio, style=style, backend_id=int(bid) if bid else None)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/image/polish")
async def api_image_polish(body: dict = Body(default={})):
    idea = (body.get("prompt") or "").strip()
    if not idea:
        raise HTTPException(400, "请输入要扩写的画面想法")
    sys_p = (
        "你是顶级视觉导演与 AI 生图提示词专家。把用户的简短中文想法扩写为一段画面感极强、光影材质构图细节饱满的中英混合提示词（120字以内），"
        "末尾附 no text, clean composition。严格只输出 JSON：{\"prompt\": \"扩写后的提示词\"}"
    )
    try:
        raw = await llm.chat([{"role": "system", "content": sys_p}, {"role": "user", "content": idea}], json_mode=True, temperature=0.7)
        d = llm.parse_json(raw)
        return {"ok": True, "prompt": d.get("prompt") or idea}
    except Exception:
        return {"ok": True, "prompt": f"{idea}，电影级自然体积光，主体层次分明，极简高级构图，8K 超清细节，no text"}


@app.get("/api/templates")
def api_templates():
    return {"templates": creator_hub.TEMPLATES}


@app.get("/api/prompts")
def api_prompts_list(kind: str = "image", category: str = "", model: str = "", q: str = ""):
    return creator_hub.list_prompts(kind=kind, category=category, model=model, q=q)


@app.get("/api/skills")
def api_skills_list(category: str = "", q: str = "", sort: str = "installs"):
    return creator_hub.list_skills(category=category, q=q, sort=sort)


@app.post("/api/skills/sync")
async def api_skills_sync(body: dict = Body(default={})):
    try:
        return await creator_hub.sync_skills_sh(limit=int(body.get("limit") or 120))
    except Exception as e:
        raise HTTPException(500, f"Skill 抓取失败：{e}")


@app.post("/api/skills/{sid}/star")
def api_skills_star(sid: int):
    r = db.one("SELECT starred FROM agent_skills WHERE id=?", (sid,))
    if not r:
        raise HTTPException(404)
    nv = 0 if r["starred"] else 1
    db.exe("UPDATE agent_skills SET starred=? WHERE id=?", (nv, sid))
    return {"ok": True, "starred": nv}


@app.post("/api/prompts/sync")
async def api_prompts_sync(body: dict = Body(default={})):
    try:
        return await creator_hub.sync_yooai_prompts(
            per_img_cat=int(body.get("per_img_cat") or 45),
            per_vid_cat=int(body.get("per_vid_cat") or 30),
        )
    except Exception as e:
        raise HTTPException(500, f"提示词同步失败：{e}")


@app.get("/api/prompts/{pid}/detail")
async def api_prompt_detail(pid: int):
    try:
        return await creator_hub.get_prompt_detail(pid)
    except Exception as e:
        raise HTTPException(404, str(e))


@app.post("/api/prompts")
def api_prompts_save(body: dict = Body(default={})):
    pid = body.get("id")
    k_in = (body.get("kind") or "image").strip()
    kind = k_in if k_in in ("image", "video", "writing") else "image"
    title = (body.get("title") or "").strip() or "未命名提示词"
    cat = (body.get("category") or "自定义").strip()
    content = (body.get("content") or "").strip()
    hint = (body.get("preview_hint") or "").strip()
    cover = (body.get("cover") or "").strip()
    model = (body.get("model") or "").strip()
    if not content:
        raise HTTPException(400, "提示词内容不能为空")
    if pid:
        db.exe("UPDATE prompts SET kind=?, title=?, category=?, content=?, preview_hint=?, cover=?, model=? WHERE id=?", (kind, title, cat, content, hint, cover, model, int(pid)))
        return {"ok": True, "id": int(pid)}
    nid = db.exe(
        "INSERT INTO prompts(kind,title,category,content,preview_hint,starred,used_count,created_at,cover,model) VALUES(?,?,?,?,?,0,0,?,?,?)",
        (kind, title, cat, content, hint, time.time(), cover, model),
    )
    return {"ok": True, "id": nid}


@app.post("/api/prompts/{pid}/star")
def api_prompts_star(pid: int):
    r = db.one("SELECT starred FROM prompts WHERE id=?", (pid,))
    if not r:
        raise HTTPException(404)
    nv = 0 if r["starred"] else 1
    db.exe("UPDATE prompts SET starred=? WHERE id=?", (nv, pid))
    return {"ok": True, "starred": nv}


@app.post("/api/prompts/{pid}/run")
async def api_prompts_run(pid: int, body: dict = Body(default={})):
    r = db.one("SELECT * FROM prompts WHERE id=?", (pid,))
    if not r:
        raise HTTPException(404)
    topic = (body.get("topic") or "AI 效率工作流").strip()
    db.exe("UPDATE prompts SET used_count = used_count + 1 WHERE id=?", (pid,))
    filled = r["content"].replace("{主题}", topic)
    raw = await llm.chat([{"role": "user", "content": filled + "\n\n请直接给出高质量正文结果，无需输出 JSON。"}], json_mode=False, temperature=0.75)
    return {"ok": True, "output": raw, "filled_prompt": filled}


@app.delete("/api/prompts/{pid}")
def api_prompts_delete(pid: int):
    db.exe("DELETE FROM prompts WHERE id=?", (pid,))
    return {"ok": True}


@app.get("/api/inspirations")
def api_inspirations_list():
    return {"items": db.q("SELECT * FROM inspirations ORDER BY id DESC LIMIT 100")}


@app.post("/api/inspirations")
def api_inspirations_add(body: dict = Body(default={})):
    txt = (body.get("text") or "").strip()
    if not txt:
        raise HTTPException(400, "请输入灵感或闪念内容")
    tags = body.get("tags") if isinstance(body.get("tags"), list) else []
    iid = db.exe("INSERT INTO inspirations(text,tags,source_hint,status,created_at) VALUES(?,?,?,'inbox',?)", (txt, db.dumps(tags), body.get("source_hint") or "", time.time()))
    return {"ok": True, "id": iid}


@app.delete("/api/inspirations/{iid}")
def api_inspirations_del(iid: int):
    db.exe("DELETE FROM inspirations WHERE id=?", (iid,))
    return {"ok": True}


@app.post("/api/inspirations/spark")
async def api_inspirations_spark(body: dict = Body(default={})):
    kw = (body.get("keyword") or "").strip() or "AI 个人工作台"
    prompt = (
        f"围绕方向「{kw}」，裂变出 8 个极具爆款潜力的自媒体选题（覆盖反常识暴论、亲测数字复盘、踩坑避雷、保姆级干货清单 4 类）。\n"
        "严格只输出 JSON：{\"angles\": [{\"type\": \"反常识暴论\", \"title\": \"爆款标题\", \"hook\": \"前3秒切入点（40字内）\", \"ctr\": 92}, ...]}"
    )
    try:
        raw = await llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=0.82)
        d = llm.parse_json(raw)
        angles = d.get("angles") if isinstance(d, dict) else []
        if angles:
            return {"ok": True, "keyword": kw, "angles": angles}
    except Exception:
        pass
    return {
        "ok": True,
        "keyword": kw,
        "angles": [
            {"type": "反常识暴论", "title": f"别再盲目囤「{kw}」教程了：真正拉开差距的只有这 1 个动作", "hook": "打破收藏=学会的错觉，直接给出最小可执行闭环", "ctr": 91},
            {"type": "亲测数字复盘", "title": f"死磕「{kw}」30 天后，我砍掉了 80% 伪需求（附在用清单）", "hook": "用真实前后耗时对比建立极强信任感", "ctr": 89},
            {"type": "踩坑避雷", "title": f"新手做「{kw}」最容易踩的 3 个隐形大坑，第 2 个最费时间", "hook": "损失厌恶心理钩子，停留率与评论率极高", "ctr": 88},
            {"type": "保姆级清单", "title": f"普通人零基础跑通「{kw}」：10 分钟抄作业配置全公开", "hook": "极低上手门槛 + 即拿即用步骤，高收藏率", "ctr": 90},
        ],
    }


@app.get("/api/assets")
def api_assets_list(kind: str = "", q: str = ""):
    return {"items": creator_hub.list_all_media(kind_filter=kind, q=q)}


@app.delete("/api/assets/{name}")
def api_assets_del(name: str):
    safe = re.sub(r"[^A-Za-z0-9_.\-]", "", name)
    p = config.MEDIA / safe
    if p.exists() and p.is_file():
        p.unlink()
    db.exe("DELETE FROM image_logs WHERE url=?", (f"/files/media/{safe}",))
    return {"ok": True}


@app.get("/api/history")
def api_history_list(kind: str = "", q: str = ""):
    return {"items": creator_hub.list_creation_history(kind=kind, q=q)}


@app.get("/api/super_topics")
def api_super_topics(
    channel: str = "all", tag: str = "", q: str = "",
    days: int = 0, fmt: str = "", sort: str = "score", trash: int = 0, limit: int = 80,
):
    return creator_hub.query_super_topics(
        channel=channel, tag=tag, q=q, days=days, fmt=fmt, sort=sort, trash=trash, limit=limit,
    )


@app.post("/api/items/{item_id}/comment_analysis")
async def api_item_comment_analysis(item_id: str, force: int = 0):
    try:
        return await creator_hub.analyze_item_comments(item_id, force=bool(force))
    except Exception as e:
        raise HTTPException(400, str(e))


@app.get("/api/deconstruct/list")
def api_deconstruct_list():
    return {"items": creator_hub.list_deconstructions()}


@app.post("/api/deconstruct")
async def api_deconstruct(body: dict = Body(default={})):
    try:
        return await creator_hub.deconstruct_content(
            item_id=str(body.get("item_id") or ""),
            raw_input=str(body.get("input") or ""),
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@app.delete("/api/deconstruct/{did}")
def api_deconstruct_del(did: int):
    db.exe("DELETE FROM deconstructions WHERE id=?", (did,))
    return {"ok": True}


@app.get("/api/daily_picks")
def api_daily_picks(offset: int = 0):
    """「今日必做 3 题」极速拍板卡：自动从 3000+ 库中精选 1 条黑马爆款 + 1 条 AI/开源硬货 + 1 条高分羊毛。"""
    off = max(0, int(offset)) % 12
    picks: list[dict] = []

    # 1) 今日黑马爆款（红抖B站高互动）
    hot = db.one(
        "SELECT * FROM items WHERE status!='ignored' AND source IN ('xhs_hot','douyin_hot','bili_hot') "
        "ORDER BY score DESC, published_at DESC LIMIT 1 OFFSET ?",
        (off,),
    )
    if hot:
        ex = hot.get("extra") or {}
        t = re.sub(r"^【[^】]+】", "", ex.get("zh_title") or hot["title"]).strip()
        picks.append({
            "slot": "🔥 今日黑马爆款",
            "tone": "hot",
            "score": f"流量分 {hot['score']}",
            "source": hot.get("source_label") or "热榜",
            "title": t,
            "reason": "大众情绪共鸣强、自带讨论度，极适合做成 60s 口播或小红书图文。",
            "input": hot.get("url") or t,
            "item_id": hot["id"],
        })

    # 2) 今日 AI / 开源硬货
    ai = db.one(
        "SELECT * FROM items WHERE status!='ignored' AND (category='AI / 工具' OR source IN ('github_new','github_trending','hn_front','producthunt')) "
        "ORDER BY score DESC, published_at DESC LIMIT 1 OFFSET ?",
        (off,),
    )
    if ai:
        ex = ai.get("extra") or {}
        t = re.sub(r"^【[^】]+】", "", ex.get("zh_title") or ai["title"]).strip()
        picks.append({
            "slot": "🤖 AI 与开源硬货",
            "tone": "ai",
            "score": f"流量分 {ai['score']}",
            "source": ai.get("source_label") or "AI情报",
            "title": t,
            "reason": "高关注度新工具/技术突破，写成保姆级上手实测极易拿高收藏。",
            "input": ai.get("url") or t,
            "item_id": ai["id"],
        })

    # 3) 今日高分羊毛 / 工具福利
    dl = db.one(
        "SELECT * FROM deals WHERE is_read=0 ORDER BY rank_score DESC, published_at DESC LIMIT 1 OFFSET ?",
        (off,),
    ) or db.one("SELECT * FROM deals ORDER BY rank_score DESC, published_at DESC LIMIT 1 OFFSET ?", (off,))
    if dl:
        ex = dl.get("extra") or {}
        t = (ex.get("title_zh") or dl["title"]).strip()
        picks.append({
            "slot": "🏷️ 高分羊毛福利",
            "tone": "deal",
            "score": f"综合 {round(float(dl.get('rank_score') or 0), 1)}",
            "source": (dl.get("source") or "").upper(),
            "title": t,
            "reason": "免费/高性价比稀缺信息差，写成 30 秒速报帖天然自带转发与涨粉。",
            "input": dl.get("url") or t,
            "item_id": "",
        })

    return {"offset": off, "picks": picks}


@app.post("/api/articles/{aid}/polish_and_cover")
async def api_article_polish_and_cover(aid: int, body: dict = Body(default={})):
    """一条龙出片 Step 1：一键对当前平台正文「去 AI 味润色」+ 自动生成 16:9 高清封面（保留一键撤销快照）。"""
    art = db.one("SELECT * FROM articles WHERE id=?", (aid,))
    if not art:
        raise HTTPException(404, "文章不存在")
    plat = (body.get("platform") or "wechat").strip()
    force_cover = bool(body.get("force_cover", False))
    vars_dict = dict(art.get("variants") or {})
    text = (body.get("text") if body.get("text") is not None else vars_dict.get(plat) or "").strip()
    if not text:
        raise HTTPException(400, "当前平台正文为空，请先输入内容或生成初稿")

    style_map = {"wechat": "wechat", "xhs": "xhs", "x": "x", "zhihu": "zhihu", "douyin": "xhs"}
    hu_task = creator.humanize(text, style_map.get(plat, "wechat"), "medium")
    need_cov = force_cover or not (art.get("cover") or "").strip()
    cov_task = creator_hub.generate_image(art["title"], ratio="16:9", style="editorial") if need_cov else None

    if cov_task:
        hu_res, cov_res = await asyncio.gather(hu_task, cov_task, return_exceptions=True)
    else:
        hu_res, cov_res = await hu_task, None

    if isinstance(hu_res, Exception):
        raise HTTPException(500, f"去 AI 味失败：{hu_res}")

    prev_snap = dict(vars_dict)
    vars_dict[plat] = hu_res.get("rewritten") or text
    new_cover = art.get("cover") or ""
    cover_note = ""
    if isinstance(cov_res, dict) and cov_res.get("url"):
        new_cover = cov_res["url"]
        cover_note = f" · 已自动配好封面 ({cov_res.get('backend')})"

    db.exe(
        "UPDATE articles SET variants=?, prev_variants=?, cover=?, updated_at=? WHERE id=?",
        (db.dumps(vars_dict), db.dumps(prev_snap), new_cover, time.time(), aid),
    )
    return {
        "ok": True,
        "article": db.one("SELECT * FROM articles WHERE id=?", (aid,)),
        "before_score": (hu_res.get("before") or {}).get("score", 0),
        "after_score": (hu_res.get("after") or {}).get("score", 0),
        "cover_note": cover_note,
    }


# ------------------------------------------------------------------ 个人收藏外链导航 (SQLite kv 持久化)
_DEFAULT_BOOKMARKS = [
    {
        "id": "bm-popost",
        "title": "Popost · 10+ 社媒爆款视频/图文复刻",
        "url": "https://github.com/PopostAI/popost",
        "desc": "开源爆款复刻工具，粘贴 INS/TikTok/YouTube/X/小红书/抖音/B站等 14 平台链接复刻视频与图文，内置 200+ 模板。",
        "highlights": ["14 平台复刻", "200+ 模板", "已集成工作台"],
        "tag": "AI 工具",
        "ico": "🔥",
        "color": "#ef4444",
    },
    {
        "id": "bm-ai-video-guide",
        "title": "AI 视频运镜指南 · ai-camera-director",
        "url": "https://github.com/lonely-dance-lab/ai-video-guide",
        "desc": "@Lonely__MH 开源的 AI 视频运镜保姆级教程与 Skill，含 7 大提示词模板与 22 种运镜字典。",
        "highlights": ["运镜字典", "开源 Skill", "已收入提示词库"],
        "tag": "美学提示词",
        "ico": "🎥",
        "color": "#d97706",
    },
    {
        "id": "bm-forma-3d",
        "title": "Forma · 1.2MB Rust 极速 3D 建模 MCP",
        "url": "https://github.com/wrong-nebula/forma",
        "desc": "专为 AI Agent 打造的 1.2MB 纯 Rust 无头 Blender 替代品，支持 3D B-rep 建模、CLI 与 MCP 服务。",
        "highlights": ["AI 3D 建模", "Rust/MCP", "仅 1.2MB"],
        "tag": "AI 工具",
        "ico": "🧊",
        "color": "#ea580c",
    },
    {
        "id": "bm-muse-use-cases",
        "title": "Muse 实战案例库",
        "url": "https://jaxxchen003.github.io/muse-use-cases/",
        "desc": "看别人怎么用 Meta AI 智能体 Muse 搞副业/提效，收录 X、Reddit、IG 真实高赞玩法。",
        "highlights": ["AI 真实玩法", "每日更新", "找选题灵感"],
        "tag": "AI 案例",
        "ico": "💡",
        "color": "#4f46e5",
    },
    {
        "id": "bm-byte-sized-algo",
        "title": "Byte-Sized Algorithms · 算法动画",
        "url": "https://byte-sized-algorithms.vercel.app/#/big-o/1",
        "desc": "用交互式动画把 Big-O 复杂度和经典算法一步步演给你看，零枯燥公式。",
        "highlights": ["交互动画", "算法可视化", "免费学习"],
        "tag": "互动学习",
        "ico": "🧮",
        "color": "#0891b2",
    },
    {
        "id": "bm-iamtechartist",
        "title": "I Am Tech Artist · 技术美术灵感",
        "url": "https://iamtechartist.com/",
        "desc": "找高端 3D 渲染、Shader 光影、前沿动态视觉特效的顶级参考库。",
        "highlights": ["3D/Shader", "视觉动效", "高审美参考"],
        "tag": "视觉设计",
        "ico": "🌀",
        "color": "#7c3aed",
    },
    {
        "id": "bm-awwwards-sotm",
        "title": "Awwwards · 全球月度最佳网站",
        "url": "https://www.awwwards.com/websites/sites_of_the_month/",
        "desc": "抄全球最顶级的网页排版、交互动效与品牌视觉设计，每月更新获奖作品。",
        "highlights": ["顶级网页设计", "动效标杆", "月度精选"],
        "tag": "视觉设计",
        "ico": "🏆",
        "color": "#111827",
    },
    {
        "id": "bm-neverupload",
        "title": "NeverUpload · 隐私本地文件工具箱",
        "url": "https://neverupload.lol/",
        "desc": "压图、转格式、剪音视频、处理 PDF 全在浏览器本地完成，绝不上传服务器。",
        "highlights": ["100%本地隐私", "免上传", "多合一工具"],
        "tag": "效率工具",
        "ico": "🔒",
        "color": "#059669",
    },
    {
        "id": "bm-b2tf",
        "title": "B2TF · 复古未来互动体验站",
        "url": "https://www.b2tf.app/",
        "desc": "高质感复古未来风格创意网页与交互体验参考，适合找页面动效与视觉灵感。",
        "highlights": ["创意交互", "复古未来风", "设计参考"],
        "tag": "视觉设计",
        "ico": "⚡",
        "color": "#ea580c",
    },
    {
        "id": "bm-worldof-tools",
        "title": "World of Tools · 全球免费工具导航",
        "url": "https://worldof.tools/",
        "desc": "按场景整理全球独立开发者做的实用小工具（设计/写作/开发/AI），一站找齐。",
        "highlights": ["工具导航", "精选独立产品", "效率提速"],
        "tag": "效率工具",
        "ico": "🧰",
        "color": "#0284c7",
    },
    {
        "id": "bm-esp-labs",
        "title": "ESP Labs · 中文技术实验日志",
        "url": "https://esp-labs-web.pages.dev/#/log?lang=zh",
        "desc": "中文版交互式软硬件与前沿技术实验记录，适合深度技术调研和硬核选题。",
        "highlights": ["中文界面", "硬核实验", "交互文档"],
        "tag": "互动学习",
        "ico": "🧪",
        "color": "#6366f1",
    },
    {
        "id": "bm-suprsub-gemini",
        "title": "SuprSub · Gemini 订阅入口",
        "url": "https://suprsub.shop/gemini",
        "desc": "快速查看和办理 Gemini 高级会员/API 订阅服务的直达入口。",
        "highlights": ["Gemini 订阅", "账号服务", "一键直达"],
        "tag": "AI 工具",
        "ico": "💎",
        "color": "#4f46e5",
    },
    {
        "id": "bm-protocol-explorer",
        "title": "Protocol Explorer · 网络协议可视化",
        "url": "https://protocol-explorer-alpha.vercel.app/",
        "desc": "把 HTTP、TCP、DNS、TLS 等底层网络协议拆成交互图解，点一点就看懂原理。",
        "highlights": ["协议图解", "交互式教学", "科普素材"],
        "tag": "互动学习",
        "ico": "📡",
        "color": "#0891b2",
    },
    {
        "id": "bm-lemo-opuscar",
        "title": "Lemo OpusCar · 创意展示（中文）",
        "url": "https://lemomo-ai.github.io/lemo-opuscar/zh/",
        "desc": "Lemo AI 出品的中文创意交互展示页，适合看 AI 产品叙事与页面呈现方式。",
        "highlights": ["中文展示", "AI 产品叙事", "交互参考"],
        "tag": "AI 案例",
        "ico": "🚗",
        "color": "#7c3aed",
    },
    {
        "id": "bm-directors-lookbook",
        "title": "Director's Lookbook · 导演美学卡",
        "url": "https://directorslookbook.app/",
        "desc": "845 张电影级胶片、镜头、布光与 5 色调色板卡，直接拼出大片 AI 提示词。",
        "highlights": ["845 张卡牌", "电影级光影", "已内置本站"],
        "tag": "美学提示词",
        "ico": "🎞️",
        "color": "#d97706",
    },
    {
        "id": "bm-aiartg",
        "title": "丹青画廊 · AI 绘画提示词",
        "url": "https://aiartg.github.io/",
        "desc": "精选高审美 AI 艺术作品，看图一键抄完整中英文绘画提示词。",
        "highlights": ["高清原图", "直接抄词", "已内置本站"],
        "tag": "美学提示词",
        "ico": "🎨",
        "color": "#db2777",
    },
    {
        "id": "bm-yooai",
        "title": "YooAI · 图文/视频提示词库",
        "url": "https://yooai.site/zh-hans",
        "desc": "按人像/电商/建筑/广告短片等 18 个题材分类的中文生图与生视频提示词站。",
        "highlights": ["18 大分类", "图片+视频", "已内置本站"],
        "tag": "美学提示词",
        "ico": "✨",
        "color": "#059669",
    },
    {
        "id": "bm-skills-sh",
        "title": "skills.sh · 全球 Agent 技能榜",
        "url": "https://skills.sh/",
        "desc": "实时查看全球最火的 Claude Code / Codex / Cursor Skill，一行命令安装。",
        "highlights": ["全球热榜", "一行安装", "已内置本站"],
        "tag": "AI 工具",
        "ico": "🧩",
        "color": "#2563eb",
    },
]


def _load_bookmarks() -> list[dict]:
    raw = db.kv_get("user_bookmarks")
    if isinstance(raw, list) and raw:
        deleted = set(db.kv_get("user_bookmarks_deleted") or [])
        def_map = {d["id"]: d for d in _DEFAULT_BOOKMARKS}
        ex_ids = {x.get("id") for x in raw}
        changed = False
        # 为已存在的默认项补齐最新的清晰中文描述与 highlights 亮点标签
        for item in raw:
            d = def_map.get(item.get("id"))
            if d and not item.get("highlights"):
                item["desc"] = d["desc"]
                item["highlights"] = d["highlights"]
                item["title"] = d["title"]
                item["tag"] = d["tag"]
                changed = True
        for d in _DEFAULT_BOOKMARKS:
            if d["id"] not in ex_ids and d["id"] not in deleted:
                raw.insert(0, d)
                changed = True
        if changed:
            db.kv_set("user_bookmarks", raw)
        return raw
    db.kv_set("user_bookmarks", _DEFAULT_BOOKMARKS)
    return list(_DEFAULT_BOOKMARKS)


@app.get("/api/bookmarks")
def api_bookmarks_list():
    return {"items": _load_bookmarks()}


@app.post("/api/bookmarks")
def api_bookmarks_add(body: dict = Body(...)):
    title = (body.get("title") or "").strip()
    url = (body.get("url") or "").strip()
    if not url:
        raise HTTPException(400, "请输入网址")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if not title:
        title = url.replace("https://", "").replace("http://", "").split("/")[0]
    items = _load_bookmarks()
    item = {
        "id": f"bm-{int(time.time() * 1000)}",
        "title": title[:80],
        "url": url[:400],
        "desc": (body.get("desc") or "").strip()[:240],
        "tag": (body.get("tag") or "个人收藏").strip()[:24],
        "ico": (body.get("ico") or "⭐").strip()[:4],
        "color": (body.get("color") or "#2563eb").strip()[:24],
    }
    items.insert(0, item)
    db.kv_set("user_bookmarks", items)
    return {"ok": True, "item": item, "items": items}


@app.delete("/api/bookmarks/{bid}")
def api_bookmarks_del(bid: str):
    items = [x for x in _load_bookmarks() if x.get("id") != bid]
    deleted = list(set(db.kv_get("user_bookmarks_deleted") or []) | {bid})
    db.kv_set("user_bookmarks_deleted", deleted)
    db.kv_set("user_bookmarks", items)
    return {"ok": True, "items": items}


# ------------------------------------------------------------------ 🏷️ 自媒体流量标签与官方活动
@app.get("/api/traffic_tags")
def api_traffic_tags(platform: str = "", status: str = "", q: str = ""):
    return creator_hub.list_traffic_tags(platform=platform, status=status, q=q)


@app.post("/api/traffic_tags/sync")
async def api_traffic_tags_sync():
    try:
        res = await creator_hub.sync_traffic_tags()
        return {"ok": True, "count": res["count"], "msg": f"已同步 {res['count']} 条官方流量标签与创作活动"}
    except Exception as e:
        raise HTTPException(500, f"同步失败：{e}")


# ------------------------------------------------------------------ 💬 微信数据分析大屏 (H1088880/wechat-data-dashboard)
_WECHAT_DASH_PROC = None
_WECHAT_DASH_PORT = 7890
_WECHAT_DASH_DIR = config.ROOT / "vendor" / "wechat-data-dashboard" / "assets" / "app"


def _wechat_dash_alive() -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", _WECHAT_DASH_PORT), timeout=0.4):
            return True
    except OSError:
        return False


@app.get("/api/wechat_dash/status")
def api_wechat_dash_status():
    installed = (_WECHAT_DASH_DIR / "server.py").exists()
    running = _wechat_dash_alive()
    return {
        "installed": installed,
        "running": running,
        "port": _WECHAT_DASH_PORT,
        "index_url": f"http://127.0.0.1:{_WECHAT_DASH_PORT}/index.html",
        "bigscreen_url": f"http://127.0.0.1:{_WECHAT_DASH_PORT}/bigscreen.html",
    }


def _cleanup_wechat_dash():
    """清理残留的 7890 服务进程与卡死的 lldb 进程，并清理不含 .db 的空 decrypted 目录。"""
    import subprocess
    global _WECHAT_DASH_PROC
    if _WECHAT_DASH_PROC and _WECHAT_DASH_PROC.poll() is None:
        _WECHAT_DASH_PROC.terminate()
    _WECHAT_DASH_PROC = None
    subprocess.run(["pkill", "-f", "server.py 7890"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-f", "wb_memdump.bin"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    dec_dir = _WECHAT_DASH_DIR / "decrypted"
    if dec_dir.exists() and not any(dec_dir.rglob("*.db")):
        import shutil
        shutil.rmtree(dec_dir, ignore_errors=True)


@app.post("/api/wechat_dash/start")
async def api_wechat_dash_start():
    global _WECHAT_DASH_PROC
    if not (_WECHAT_DASH_DIR / "server.py").exists():
        raise HTTPException(404, "未找到 vendor/wechat-data-dashboard")
    if not _wechat_dash_alive():
        import subprocess, sys
        _cleanup_wechat_dash()
        await asyncio.sleep(0.2)
        # 若已有解密好的账号目录则直接 --auto 秒开；否则用 --no-auto 避免启动阶段同步跑 lldb 卡死 300 秒
        dec_dir = _WECHAT_DASH_DIR / "decrypted"
        has_decrypted = dec_dir.exists() and any(dec_dir.rglob("*.db"))
        flag = "--auto" if has_decrypted else "--no-auto"
        cmd = [sys.executable, "-u", "server.py", str(_WECHAT_DASH_PORT), flag]
        _WECHAT_DASH_PROC = subprocess.Popen(
            cmd,
            cwd=str(_WECHAT_DASH_DIR),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(30):
            if _wechat_dash_alive():
                break
            await asyncio.sleep(0.35)
    running = _wechat_dash_alive()
    return {
        "ok": running,
        "running": running,
        "index_url": f"http://127.0.0.1:{_WECHAT_DASH_PORT}/index.html",
        "bigscreen_url": f"http://127.0.0.1:{_WECHAT_DASH_PORT}/bigscreen.html",
        "msg": "微信数据分析大屏已启动 (Port 7890)" if running else "启动超时，请检查 7890 端口日志",
    }


@app.post("/api/wechat_dash/stop")
def api_wechat_dash_stop():
    _cleanup_wechat_dash()
    return {"ok": True, "running": _wechat_dash_alive()}


@app.post("/api/wechat_dash/demo")
async def api_wechat_dash_demo():
    """生成内置示例微信库并用 --data sample 重启 7890 大屏，立即可看满屏热力图与词云效果。"""
    global _WECHAT_DASH_PROC
    import subprocess, sys
    if not (_WECHAT_DASH_DIR / "sample.py").exists():
        raise HTTPException(404, "未找到 sample.py")
    subprocess.run([sys.executable, "sample.py"], cwd=str(_WECHAT_DASH_DIR), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if _WECHAT_DASH_PROC and _WECHAT_DASH_PROC.poll() is None:
        _WECHAT_DASH_PROC.terminate()
        try:
            _WECHAT_DASH_PROC.wait(timeout=3)
        except Exception:
            pass
    # 若 7890 被旧进程占用，先尝试释放
    subprocess.run(["pkill", "-f", "server.py 7890"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(0.5)
    cmd = [sys.executable, "-u", "server.py", str(_WECHAT_DASH_PORT), "--data", str(_WECHAT_DASH_DIR / "sample")]
    _WECHAT_DASH_PROC = subprocess.Popen(cmd, cwd=str(_WECHAT_DASH_DIR), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        if _wechat_dash_alive():
            break
        await asyncio.sleep(0.35)
    return {"ok": _wechat_dash_alive(), "msg": "已加载示例数据，大屏已点亮！"}


# ------------------------------------------------------------------ ✈️ TGbox Telegram 频道/群组/机器人专栏
@app.get("/api/tgbox")
def api_tgbox_list(kind: str = "", q: str = ""):
    return creator_hub.list_tgbox(kind=kind, q=q)


@app.post("/api/tgbox/sync")
async def api_tgbox_sync():
    try:
        res = await creator_hub.sync_tgbox()
        return {"ok": True, "count": res["count"], "msg": f"已同步 {res['count']} 个 Telegram 热门频道/群组/机器人"}
    except Exception as e:
        raise HTTPException(500, f"同步失败：{e}")


# ------------------------------------------------------------------ 🔥 全网热榜 18 平台聚合 + 提示词一键换主体/翻译
_HOTBOARD_PLATS = [
    ("weibo", "微博", "🔥"),
    ("zhihu", "知乎", "📘"),
    ("douyin", "抖音", "🎵"),
    ("bilibili", "哔哩哔哩", "📺"),
    ("baidu", "百度热搜", "🔍"),
    ("toutiao", "今日头条", "📰"),
    ("36kr", "36氪", "💼"),
    ("huxiu", "虎嗅", "🐯"),
    ("sspai", "少数派", "⚡"),
    ("ithome", "IT之家", "💻"),
    ("juejin", "掘金", "⛏️"),
    ("hupu", "虎扑", "🏀"),
    ("v2ex", "V2EX", "🌐"),
    ("hellogithub", "GitHub热榜", "🐙"),
    ("thepaper", "澎湃新闻", "🗞️"),
    ("douban-movie", "豆瓣电影", "🎬"),
    ("weread", "微信读书", "📖"),
]
_HOTBOARD_CACHE: dict[str, tuple[float, list[dict]]] = {}


@app.get("/api/hotboard")
async def api_hotboard(site: str = "weibo"):
    valid = {k for k, _, _ in _HOTBOARD_PLATS}
    if site not in valid:
        site = "weibo"
    now = time.time()
    cached = _HOTBOARD_CACHE.get(site)
    if cached and (now - cached[0]) < 300:
        items = cached[1]
    else:
        items = []
        kw: dict = {"timeout": 10.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
        if config.active_proxy():
            kw["proxy"] = config.active_proxy()
        try:
            async with httpx.AsyncClient(**kw) as cl:
                r = await cl.get(f"https://uapis.cn/api/v1/misc/hotboard?type={site}")
                if r.status_code == 200:
                    data = r.json()
                    for idx, it in enumerate((data.get("list") or [])[:40], 1):
                        title = str(it.get("title") or "").strip()
                        if not title:
                            continue
                        items.append({
                            "index": it.get("index") or idx,
                            "title": title,
                            "url": str(it.get("url") or it.get("mobile_url") or ""),
                            "hot": str(it.get("hot_value") or it.get("hot") or ""),
                        })
        except Exception:
            pass
        if items:
            _HOTBOARD_CACHE[site] = (now, items)
    return {
        "site": site,
        "platforms": [{"id": k, "name": n, "ico": i} for k, n, i in _HOTBOARD_PLATS],
        "items": items,
        "updated_at": (_HOTBOARD_CACHE.get(site) or (now, []))[0],
    }


@app.post("/api/prompts/remix")
async def api_prompt_remix(body: dict = Body(...)):
    """AI 一键换主体改写或中英双语翻译提示词。"""
    origin = (body.get("prompt") or "").strip()
    instruction = (body.get("instruction") or "").strip()
    if not origin:
        raise HTTPException(400, "缺少原提示词")
    if not instruction:
        instruction = "翻译成自然流畅的中文，并附上可直接用于生图的高质量英文提示词"
    sys_msg = (
        "你是顶级 AI 绘画/视频提示词总监。根据用户的改写或翻译要求，"
        "严格保留原提示词的光影、构图、镜头语言和审美质感，输出改写后的高质量结果。"
        "不要废话，直接输出成品提示词（若用户要求换主体，先给英文生图词，再附简短中文说明）。"
    )
    user_msg = f"【原提示词】\n{origin[:3000]}\n\n【用户要求】\n{instruction}"
    out = await asyncio.to_thread(llm.ask, user_msg, sys_msg)
    return {"ok": True, "output": (out or "").strip()}


@app.post("/api/bootstrap")
async def api_bootstrap():
    """开源冷启动一键初始化：免 API Key 并发同步提示词画廊 + Skill 榜 + 流量标签 + TG 频道 + 公开选题。"""
    results: dict[str, str] = {}

    async def _run(name: str, coro):
        try:
            r = await coro
            results[name] = str(r.get("count") or r.get("total") or r.get("added") or "ok") if isinstance(r, dict) else "ok"
        except Exception as e:
            results[name] = f"skip:{str(e)[:40]}"

    await asyncio.gather(
        _run("prompts", creator_hub.sync_yooai_prompts()),
        _run("skills", creator_hub.sync_skills_sh()),
        _run("traffic_tags", creator_hub.sync_traffic_tags()),
        _run("tgbox", creator_hub.sync_tgbox()),
    )
    return {"ok": True, "results": results, "msg": "公开数据初始化完成！提示词、Skill 榜、流量标签与 TG 频道已全部就绪"}


# ------------------------------------------------------------------ 🔥 Popost 14 平台爆款复刻 + 199 套内置中文模板库
_POPOST_TPL_CACHE: list[dict] | None = None


def _load_popost_templates() -> list[dict]:
    global _POPOST_TPL_CACHE
    if _POPOST_TPL_CACHE is not None:
        return _POPOST_TPL_CACHE
    idx_path = config.ROOT / "node_modules" / "popost" / "templates" / "community" / "index.json"
    if not idx_path.exists():
        return []
    raw = json.loads(idx_path.read_text("utf-8"))
    out: list[dict] = []
    for t in (raw.get("templates") or []):
        zh = ((t.get("copy") or {}).get("zh") or {})
        en = ((t.get("copy") or {}).get("en") or {})
        goals = ((t.get("match") or {}).get("goals") or [])[:4]
        out.append({
            "id": t.get("id") or "",
            "platform": (t.get("platform") or "general").lower(),
            "name": zh.get("name") or en.get("name") or t.get("id") or "",
            "summary": zh.get("summary") or en.get("summary") or "",
            "use_when": zh.get("useWhen") or en.get("useWhen") or "",
            "instructions": zh.get("instructions") or en.get("instructions") or "",
            "output": zh.get("output") or en.get("output") or "",
            "goals": goals,
        })
    _POPOST_TPL_CACHE = out
    return out


@app.get("/api/popost/templates")
def api_popost_templates(platform: str = "", q: str = ""):
    all_t = _load_popost_templates()
    plat_counts: dict[str, int] = {}
    for x in all_t:
        p = x["platform"]
        plat_counts[p] = plat_counts.get(p, 0) + 1
    rows = list(all_t)
    if platform:
        rows = [x for x in rows if x["platform"] == platform]
    if q.strip():
        ql = q.strip().lower()
        rows = [
            x for x in rows
            if ql in x["name"].lower()
            or ql in x["summary"].lower()
            or ql in x["use_when"].lower()
            or ql in x["id"].lower()
            or any(ql in str(g).lower() for g in x["goals"])
        ]
    cli_ok = (config.ROOT / "node_modules" / ".bin" / "popost").exists()
    return {
        "installed": cli_ok,
        "total": len(all_t),
        "platforms": [{"id": k, "count": v} for k, v in sorted(plat_counts.items(), key=lambda kv: -kv[1])],
        "items": rows,
    }


@app.get("/api/popost/templates/{tid}")
def api_popost_template_detail(tid: str):
    if "/" in tid or ".." in tid:
        raise HTTPException(400, "invalid template id")
    base = config.ROOT / "node_modules" / "popost" / "templates" / "community" / tid
    md_path = base / "TEMPLATE.md"
    if not md_path.exists():
        md_path = base / "SKILL.md"
    content = md_path.read_text("utf-8", errors="ignore")[:8000] if md_path.exists() else "未找到该模板详情文件"
    return {"id": tid, "content": content}


@app.post("/api/popost/remake")
async def api_popost_remake(body: dict = Body(...)):
    """粘贴全球 14 平台社媒链接或选用 Popost 模板，一键复刻爆款视频/图文脚本并送入 8 步流水线。"""
    url = (body.get("url") or "").strip()
    new_topic = (body.get("topic") or "").strip()
    tpl_id = (body.get("template_id") or "").strip()
    if not url and not new_topic and not tpl_id:
        raise HTTPException(400, "请粘贴爆款链接或输入新主题 / 选择模板")

    ctx_parts: list[str] = []
    if url:
        try:
            rd = await reader.fetch_clean_markdown(url)
            if rd.get("markdown"):
                ctx_parts.append(f"【参考爆款链接内容 ({url})】\n{rd['markdown'][:2500]}")
        except Exception:
            ctx_parts.append(f"【参考爆款链接】{url}")
    tpl_name = ""
    if tpl_id and "/" not in tpl_id and ".." not in tpl_id:
        md_path = config.ROOT / "node_modules" / "popost" / "templates" / "community" / tpl_id / "TEMPLATE.md"
        if md_path.exists():
            ctx_parts.append(f"【Popost 爆款模板结构 ({tpl_id})】\n{md_path.read_text('utf-8', errors='ignore')[:2000]}")
        for t in _load_popost_templates():
            if t["id"] == tpl_id:
                tpl_name = t["name"]
                break

    topic_line = new_topic or (f"按 Popost 模板「{tpl_name}」复刻爆款" if tpl_name else f"复刻社媒爆款链接：{url}")
    if tpl_name and new_topic:
        topic_line = f"按 Popost 模板「{tpl_name}」复刻：{new_topic}"
    return await api_publish_pack({"topic": topic_line, "context": "\n\n".join(ctx_parts)})


# ------------------------------------------------------------------ 🎬 Muse 视频与提示词专栏
@app.get("/api/muse")
def api_muse_list(group: str = "", category: str = "", q: str = "", sort: str = "default"):
    return creator_hub.list_muse(group=group, category=category, q=q, sort=sort)


@app.post("/api/muse/sync")
async def api_muse_sync():
    try:
        return await creator_hub.sync_muse_cases()
    except Exception as e:
        raise HTTPException(500, f"同步失败：{e}")


@app.post("/api/muse/import")
async def api_muse_import(body: dict = Body(...)):
    url = (body.get("url") or "").strip()
    if not url:
        raise HTTPException(400, "请粘贴 X 推文链接")
    try:
        return await creator_hub.import_muse_url(url)
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/muse/{mid}/star")
def api_muse_star(mid: str):
    return creator_hub.toggle_muse_star(mid)


# ------------------------------------------------------------------ 🎬 视频分镜动效专栏 (Video ShotCraft · 124 卡 / 150 预览)
_SHOTCRAFT_CACHE: dict | None = None


@app.get("/api/shotcraft")
def api_shotcraft():
    global _SHOTCRAFT_CACHE
    if _SHOTCRAFT_CACHE is None:
        p = config.DATA / "shotcraft.json"
        if not p.exists():
            return {"stats": {}, "cards": [], "categories": []}
        _SHOTCRAFT_CACHE = json.loads(p.read_text("utf-8"))
    return _SHOTCRAFT_CACHE


@app.post("/api/shotcraft/sync")
async def api_shotcraft_sync():
    global _SHOTCRAFT_CACHE
    kw: dict = {"timeout": 20.0, "trust_env": False, "follow_redirects": True}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()
    try:
        async with httpx.AsyncClient(**kw) as cl:
            r = await cl.get("https://vincentwei1021.github.io/video-shotcraft/api/library.json")
            r.raise_for_status()
            data = r.json()
        (config.DATA / "shotcraft.json").write_text(json.dumps(data, ensure_ascii=False), "utf-8")
        _SHOTCRAFT_CACHE = data
        st = data.get("stats") or {}
        return {"ok": True, "msg": f"已同步 {st.get('cardCount', len(data.get('cards', [])))} 张分镜配方卡 · {st.get('previewCount', 0)} 个动效预览"}
    except Exception as e:
        raise HTTPException(500, f"同步失败：{e}")


# ------------------------------------------------------------------ Director's Lookbook (845 张导演美学卡组)
_LOOKBOOK_CACHE: dict | None = None


@app.get("/api/lookbook")
def api_lookbook():
    global _LOOKBOOK_CACHE
    if _LOOKBOOK_CACHE is None:
        p = config.DATA / "lookbook.json"
        if not p.exists():
            return {"moods": [], "examples": [], "cards": []}
        _LOOKBOOK_CACHE = json.loads(p.read_text("utf-8"))
    return _LOOKBOOK_CACHE


# ------------------------------------------------------------------ image proxy
@app.get("/api/img")
async def img(url: str):
    if url.startswith("/files/"):
        p = config.DATA / url[len("/files/"):]
        if p.exists():
            return FileResponse(p)
        raise HTTPException(404)
    key = hashlib.md5(url.encode()).hexdigest()
    p = config.MEDIA / key
    if not p.exists():
        if not await video.download(url, p):
            raise HTTPException(404)
    data = p.read_bytes()
    ctype = "image/png" if data[:4] == b"\x89PNG" else "image/webp" if data[8:12] == b"WEBP" else \
        "image/gif" if data[:3] == b"GIF" else "image/jpeg"
    return Response(data, media_type=ctype, headers={"Cache-Control": "max-age=604800"})
