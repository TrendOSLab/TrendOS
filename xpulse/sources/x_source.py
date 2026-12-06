"""Free X/Twitter fetching — no official API.

Backends (tried in order, configurable):
  1. twikit       — X web GraphQL with a burner account's cookies (auth_token + ct0) from 智能账号池
  2. cdp          — drive your own logged-in Chrome (started with --remote-debugging-port=9222) and
                    sniff the GraphQL responses the web app itself loads. Most human-like.
  3. syndication  — public embed endpoints (no login). Profile timelines only, heavily rate-limited.

Single tweet import (贴链导入) uses api.fxtwitter.com, then cdn.syndication.twimg.com.
"""
from __future__ import annotations

import asyncio
import json
import math
import random
import re
import time
from urllib.parse import quote

from .. import config, db
from ..util import client, human_delay, parse_time

TWEET_URL_RE = re.compile(r"(?:x|twitter|fxtwitter|vxtwitter|fixupx)\.com/(\w+)/status(?:es)?/(\d+)")


# ---------------------------------------------------------------- normalize
def to_item(t: dict, source: str, label: str) -> dict:
    text = t.get("text") or ""
    title = re.sub(r"https://t\.co/\w+", "", text).strip()
    m = {k: t.get(k, 0) or 0 for k in ("likes", "rts", "replies", "views", "bookmarks", "quotes")}
    heat = int(m["likes"] + m["rts"] * 3 + m["replies"] * 2 + m["bookmarks"] * 2 + m["quotes"] * 3)
    return {
        "id": f"x:{t['id']}",
        "source": source,
        "source_label": label,
        "ext_id": str(t["id"]),
        "title": title[:280],
        "content": title,
        "author": t.get("name") or t.get("handle"),
        "author_handle": t.get("handle"),
        "url": f"https://x.com/{t.get('handle') or 'i'}/status/{t['id']}",
        "image": (t.get("photos") or [None])[0] or t.get("video_thumb"),
        "video": t.get("video"),
        "heat": heat,
        "metrics": m,
        "published_at": t.get("created_at") or time.time(),
        "extra": {"photos": t.get("photos") or [], "lang": t.get("lang")},
    }


def _media_from_legacy(legacy: dict) -> tuple[list[str], str | None, str | None]:
    photos, video, thumb = [], None, None
    media = (legacy.get("extended_entities") or legacy.get("entities") or {}).get("media") or []
    for md in media:
        url = md.get("media_url_https") or md.get("media_url")
        if md.get("type") == "photo":
            photos.append(url)
        elif md.get("type") in ("video", "animated_gif"):
            thumb = thumb or url
            vs = [v for v in (md.get("video_info") or {}).get("variants", []) if v.get("content_type") == "video/mp4"]
            if vs:
                video = video or max(vs, key=lambda v: v.get("bitrate", 0))["url"]
    return photos, video, thumb


def parse_graphql_tweet(r: dict) -> dict | None:
    if r.get("__typename") == "TweetWithVisibilityResults":
        r = r.get("tweet") or {}
    legacy = r.get("legacy") or {}
    if "full_text" not in legacy:
        return None
    if legacy.get("retweeted_status_result"):
        inner = legacy["retweeted_status_result"].get("result") or {}
        return parse_graphql_tweet(inner)
    u = ((r.get("core") or {}).get("user_results") or {}).get("result") or {}
    ucore, ulegacy = u.get("core") or {}, u.get("legacy") or {}
    text = legacy["full_text"]
    note = (((r.get("note_tweet") or {}).get("note_tweet_results") or {}).get("result") or {}).get("text")
    if note:
        text = note
    photos, video, thumb = _media_from_legacy(legacy)
    views = (r.get("views") or {}).get("count")
    return {
        "id": legacy.get("id_str") or r.get("rest_id"),
        "text": text,
        "name": ucore.get("name") or ulegacy.get("name"),
        "handle": ucore.get("screen_name") or ulegacy.get("screen_name"),
        "created_at": parse_time(legacy.get("created_at")),
        "likes": legacy.get("favorite_count", 0),
        "rts": legacy.get("retweet_count", 0),
        "replies": legacy.get("reply_count", 0),
        "quotes": legacy.get("quote_count", 0),
        "bookmarks": legacy.get("bookmark_count", 0),
        "views": int(views) if views and str(views).isdigit() else 0,
        "photos": photos, "video": video, "video_thumb": thumb, "lang": legacy.get("lang"),
    }


def walk_graphql(obj, out: dict) -> None:
    if isinstance(obj, dict):
        if "tweet_results" in obj and isinstance(obj["tweet_results"], dict):
            res = obj["tweet_results"].get("result")
            if isinstance(res, dict):
                t = parse_graphql_tweet(res)
                if t and t["id"]:
                    out[t["id"]] = t
        for v in obj.values():
            walk_graphql(v, out)
    elif isinstance(obj, list):
        for v in obj:
            walk_graphql(v, out)


# ---------------------------------------------------------------- backend: twikit
def _pick_account() -> dict | None:
    now = time.time()
    accs = db.q("SELECT * FROM accounts WHERE platform='x' AND status!='disabled' AND cooldown_until<? "
                "ORDER BY last_used ASC", (now,))
    return accs[0] if accs else None


def _mark_account(acc: dict, ok: bool, err: str = "") -> None:
    if ok:
        db.exe("UPDATE accounts SET last_used=?, fails=0, status='ok' WHERE id=?", (time.time(), acc["id"]))
        return
    fails = acc.get("fails", 0) + 1
    cool = 15 * 60 * min(2 ** (fails - 1), 16)  # 15m,30m,1h...4h 指数退避
    status = "locked" if ("326" in err or "locked" in err.lower() or "suspend" in err.lower()) else "cooldown"
    db.exe("UPDATE accounts SET last_used=?, fails=?, cooldown_until=?, status=? WHERE id=?",
           (time.time(), fails, time.time() + cool, status, acc["id"]))


def _twikit_tweet(tw) -> dict:
    photos, video, thumb = [], None, None
    for md in getattr(tw, "media", None) or []:
        if isinstance(md, dict):
            typ, url = md.get("type"), md.get("media_url_https")
            variants = (md.get("video_info") or {}).get("variants", [])
        else:
            typ, url = getattr(md, "type", ""), getattr(md, "media_url", None) or getattr(md, "media_url_https", None)
            vi = getattr(md, "video_info", None) or {}
            variants = vi.get("variants", []) if isinstance(vi, dict) else []
            streams = getattr(md, "streams", None)
            if streams:
                variants = [{"content_type": "video/mp4", "url": s.url, "bitrate": getattr(s, "bitrate", 0) or 0}
                            for s in streams if getattr(s, "url", None)]
        if typ == "photo":
            photos.append(url)
        elif typ in ("video", "animated_gif"):
            thumb = thumb or url
            mp4 = [v for v in variants if v.get("content_type") == "video/mp4"]
            if mp4:
                video = max(mp4, key=lambda v: v.get("bitrate") or 0)["url"]
    user = getattr(tw, "user", None)
    views = getattr(tw, "view_count", 0)
    created = getattr(tw, "created_at_datetime", None)
    return {
        "id": tw.id,
        "text": getattr(tw, "full_text", None) or tw.text,
        "name": getattr(user, "name", None), "handle": getattr(user, "screen_name", None),
        "created_at": created.timestamp() if created else parse_time(getattr(tw, "created_at", None)),
        "likes": getattr(tw, "favorite_count", 0) or 0, "rts": getattr(tw, "retweet_count", 0) or 0,
        "replies": getattr(tw, "reply_count", 0) or 0, "quotes": getattr(tw, "quote_count", 0) or 0,
        "bookmarks": getattr(tw, "bookmark_count", 0) or 0,
        "views": int(views) if views and str(views).isdigit() else 0,
        "photos": photos, "video": video, "video_thumb": thumb, "lang": getattr(tw, "lang", None),
    }


async def _twikit_run(kind: str, targets: list[str], per: int) -> list[dict]:
    from twikit import Client  # lazy import

    acc = _pick_account()
    if not acc:
        raise RuntimeError("账号池里没有可用的 X 小号 Cookie")
    cfg = config.get()["x"]
    c = Client("en-US")
    c.set_cookies(acc["cookies"])
    out: list[dict] = []
    try:
        for tgt in targets:
            if kind == "search":
                res = await c.search_tweet(tgt, "Top", count=per)
            else:
                user = await c.get_user_by_screen_name(tgt.lstrip("@"))
                res = await c.get_user_tweets(user.id, "Tweets", count=per)
            out += [_twikit_tweet(t) for t in res]
            await human_delay(cfg["min_delay_s"], cfg["max_delay_s"])
        _mark_account(acc, True)
    except Exception as e:
        _mark_account(acc, False, str(e))
        if not out:
            raise
    return out


# ---------------------------------------------------------------- backend: CDP (your logged-in Chrome)
async def cdp_alive(url: str | None = None) -> bool:
    url = url or config.get()["x"]["cdp_url"]
    try:
        async with client(timeout=3) as c:
            r = await c.get(f"{url}/json/version")
            return r.status_code == 200
    except Exception:
        return False


async def sync_cookie_from_cdp(url: str | None = None) -> dict:
    """从已登录 X 的 9222 Chrome 中一键提取 auth_token + ct0 Cookie，免手动 F12 复制。"""
    from playwright.async_api import async_playwright

    url = url or config.get()["x"]["cdp_url"]
    if not await cdp_alive(url):
        raise RuntimeError(f"Chrome 9222 未运行（{url}），请先执行 ./start_chrome.sh 并登录 X 小号")
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(url)
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()
        cookies = await ctx.cookies(["https://x.com", "https://twitter.com"])
    ck = {c["name"]: c["value"] for c in cookies if c["name"] in ("auth_token", "ct0", "twid", "kdt", "guest_id")}
    if not ("auth_token" in ck and "ct0" in ck):
        raise RuntimeError("9222 Chrome 中未检测到已登录的 X Cookie（请先在弹出的 Chrome 中登录 X 小号）")
    return ck


async def _cdp_run(kind: str, targets: list[str], per: int) -> list[dict]:
    from playwright.async_api import async_playwright

    cfg = config.get()["x"]
    if not await cdp_alive(cfg["cdp_url"]):
        raise RuntimeError(f"Chrome 调试端口不可用 ({cfg['cdp_url']})，先运行 ./start_chrome.sh 并登录 X 小号")
    found: dict[str, dict] = {}
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(cfg["cdp_url"])
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await ctx.new_page()

        async def on_resp(resp):
            if "/i/api/graphql/" in resp.url and resp.status == 200:
                try:
                    walk_graphql(await resp.json(), found)
                except Exception:
                    pass

        page.on("response", on_resp)
        try:
            for tgt in targets:
                before = len(found)
                url = (f"https://x.com/search?q={quote(tgt)}&src=typed_query&f=top" if kind == "search"
                       else f"https://x.com/{tgt.lstrip('@')}")
                await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                await page.wait_for_timeout(random.randint(3500, 6000))
                for _ in range(max(1, per // 8)):
                    if len(found) - before >= per:
                        break
                    await page.mouse.wheel(0, random.randint(1800, 3200))
                    await page.wait_for_timeout(random.randint(1500, 3000))
                if "/login" in page.url or "/i/flow" in page.url:
                    raise RuntimeError("Chrome 里的 X 未登录")
                await human_delay(cfg["min_delay_s"], cfg["max_delay_s"])
        finally:
            await page.close()
            # 不关闭 browser：它是用户自己的 Chrome
    return list(found.values())


# ---------------------------------------------------------------- backend: syndication (no login)
async def _synd_run(kind: str, targets: list[str], per: int) -> list[dict]:
    if kind != "user":
        raise RuntimeError("syndication 不支持搜索")
    out: list[dict] = []
    async with client() as c:
        for name in targets:
            r = await c.get(f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{name.lstrip('@')}")
            if r.status_code != 200:
                continue
            m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', r.text, re.S)
            if not m:
                continue
            data = json.loads(m.group(1))
            entries = (((data.get("props") or {}).get("pageProps") or {}).get("timeline") or {}).get("entries") or []
            for e in entries[:per]:
                tw = (e.get("content") or {}).get("tweet")
                if not tw:
                    continue
                if tw.get("retweeted_status"):
                    tw = tw["retweeted_status"]
                photos, video, thumb = _media_from_legacy(tw)
                u = tw.get("user") or {}
                out.append({
                    "id": tw.get("id_str"), "text": tw.get("full_text") or tw.get("text", ""),
                    "name": u.get("name"), "handle": u.get("screen_name"),
                    "created_at": parse_time(tw.get("created_at")),
                    "likes": tw.get("favorite_count", 0), "rts": tw.get("retweet_count", 0),
                    "replies": tw.get("reply_count", 0), "quotes": tw.get("quote_count", 0),
                    "bookmarks": 0, "views": 0, "photos": photos, "video": video, "video_thumb": thumb,
                    "lang": tw.get("lang"),
                })
            await human_delay(2, 5)
    return out


# ---------------------------------------------------------------- backend: web_discover (zero-login!)
async def _discover_run(kind: str, targets: list[str], per: int) -> list[dict]:
    """完全免登录、免小号、免 X API：从全网（HN / Reddit / 公开检索）发现正在爆火的 X 推文链接，
    再用 api.fxtwitter.com 免费拉取完整正文、点赞/浏览/转发/配图/视频。"""
    tids: list[str] = []
    seen: set[str] = set()

    def collect(text: str):
        for _, tid in TWEET_URL_RE.findall(text or ""):
            if tid not in seen:
                seen.add(tid)
                tids.append(tid)

    async with client(timeout=15) as c:
        # 1) HN Algolia 中近期被热议的 x.com / twitter.com 推文（按 URL 字段检索）
        try:
            q_list = ["x.com", "twitter.com"] if kind == "search" else [f"x.com/{u.lstrip('@')}" for u in targets[:6]]
            for q in q_list:
                r = await c.get("https://hn.algolia.com/api/v1/search_by_date",
                                params={"query": q, "restrictSearchableAttributes": "url",
                                        "tags": "story", "hitsPerPage": 40})
                if r.status_code == 200:
                    for h in r.json().get("hits") or []:
                        collect(h.get("url") or "")
                        collect(h.get("story_text") or "")
        except Exception:
            pass
        # 2) Reddit 全网热门推文链接
        try:
            rq = "site:x.com OR site:twitter.com" if kind == "search" else " OR ".join(f"x.com/{u.lstrip('@')}" for u in targets[:6])
            r = await c.get("https://www.reddit.com/search.json",
                            params={"q": rq, "sort": "top", "t": "week", "limit": 40},
                            headers={"User-Agent": "xpulse-bot/1.0 (by /u/xpulse)"})
            if r.status_code == 200:
                for p in (r.json().get("data") or {}).get("children") or []:
                    d = p.get("data") or {}
                    collect(d.get("url") or "")
                    collect(d.get("selftext") or "")
        except Exception:
            pass
        # 3) 若前面未抓够，尝试公共 Nitter / XCancel RSS（快速超时 3s）
        if kind == "user" and len(tids) < 6:
            for host in ("https://xcancel.com", "https://nitter.poast.org"):
                got_any = False
                for u in targets[:3]:
                    try:
                        r = await c.get(f"{host}/{u.lstrip('@')}/rss", timeout=3)
                        if r.status_code == 200 and "<item>" in r.text:
                            for m in re.findall(r"/status/(\d+)", r.text):
                                if m not in seen:
                                    seen.add(m)
                                    tids.append(m)
                            got_any = True
                    except Exception:
                        break
                if got_any:
                    break

    if not tids:
        raise RuntimeError("免登录全网发现未找到推文链接（请检查网络/代理）")

    # 用 fxtwitter 并发补全推文完整数据和互动指标
    sem = asyncio.Semaphore(6)
    out: list[dict] = []

    async def enrich(tid: str):
        async with sem:
            try:
                it = await fetch_tweet(tid)
                out.append({
                    "id": it["ext_id"], "text": it["content"], "name": it["author"],
                    "handle": it["author_handle"], "created_at": it["published_at"],
                    "likes": it["metrics"].get("likes", 0), "rts": it["metrics"].get("rts", 0),
                    "replies": it["metrics"].get("replies", 0), "quotes": it["metrics"].get("quotes", 0),
                    "bookmarks": it["metrics"].get("bookmarks", 0), "views": it["metrics"].get("views", 0),
                    "photos": (it.get("extra") or {}).get("photos") or ([it["image"]] if it.get("image") else []),
                    "video": it.get("video"), "video_thumb": it.get("image") if it.get("video") else None,
                    "lang": (it.get("extra") or {}).get("lang"),
                })
            except Exception:
                pass

    await asyncio.gather(*(enrich(t) for t in tids[:max(per, 24)]))
    out.sort(key=lambda x: x["likes"] + x["rts"] * 3, reverse=True)
    return out


BACKENDS = {"twikit": _twikit_run, "cdp": _cdp_run, "syndication": _synd_run, "discover": _discover_run}


async def run(kind: str, targets: list[str], per: int | None = None) -> tuple[list[dict], str]:
    cfg = config.get()["x"]
    per = per or cfg["per_query"]
    order = list(cfg["backends"])
    if "discover" not in order:
        order.append("discover")
    errors = []
    for name in order:
        fn = BACKENDS.get(name)
        if not fn:
            continue
        try:
            res = await fn(kind, targets, per)
            if res:
                return res, name
            errors.append(f"{name}: 0 条")
        except Exception as e:
            errors.append(f"{name}: {str(e)[:120]}")
    raise RuntimeError(" | ".join(errors) or "没有可用后端")


# ---------------------------------------------------------------- sources
async def x_watch() -> list[dict]:
    accs = config.get()["x"]["watch_accounts"]
    if not accs:
        return []
    tweets, backend = await run("user", accs)
    cut = time.time() - (14 if backend == "discover" else 3) * 86400
    label = "X 监控池(免登)" if backend == "discover" else "X 监控池"
    return [to_item(t, "x_watch", label) for t in tweets if t["created_at"] > cut]


async def x_search() -> list[dict]:
    qs = config.get()["x"]["search_queries"]
    if not qs:
        return []
    tweets, backend = await run("search", qs)
    label = "X 全网黑马(免登)" if backend == "discover" else "X 全网黑马"
    return [to_item(t, "x_search", label) for t in tweets]


# ---------------------------------------------------------------- single tweet import
def _synd_token(tid: str) -> str:
    n = (int(tid) / 1e15) * math.pi
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    ip, fp = int(n), n - int(n)
    s = ""
    while ip:
        s = digits[ip % 36] + s
        ip //= 36
    s = s or "0"
    frac = ""
    for _ in range(12):
        fp *= 36
        d = int(fp)
        frac += digits[d]
        fp -= d
    return re.sub(r"(0+|\.)", "", s + "." + frac)


async def fetch_tweet(url_or_id: str) -> dict:
    m = TWEET_URL_RE.search(url_or_id)
    tid = m.group(2) if m else re.sub(r"\D", "", url_or_id)
    if not tid:
        raise ValueError("无法识别推文链接")
    async with client() as c:
        try:
            r = await c.get(f"https://api.fxtwitter.com/status/{tid}")
            j = r.json().get("tweet") if r.status_code == 200 else None
            if j:
                media = j.get("media") or {}
                vids = media.get("videos") or []
                return to_item({
                    "id": j["id"], "text": j.get("text", ""),
                    "name": (j.get("author") or {}).get("name"), "handle": (j.get("author") or {}).get("screen_name"),
                    "created_at": j.get("created_timestamp") or time.time(),
                    "likes": j.get("likes", 0), "rts": j.get("retweets", 0), "replies": j.get("replies", 0),
                    "bookmarks": j.get("bookmarks", 0) or 0, "views": j.get("views", 0) or 0,
                    "photos": [p["url"] for p in media.get("photos") or []],
                    "video": vids[0]["url"] if vids else None,
                    "video_thumb": vids[0].get("thumbnail_url") if vids else None, "lang": j.get("lang"),
                }, "manual", "手工贴链")
        except Exception:
            pass
        r = await c.get("https://cdn.syndication.twimg.com/tweet-result",
                        params={"id": tid, "lang": "en", "token": _synd_token(tid)})
        r.raise_for_status()
        tw = r.json()
        photos = [p["url"] for p in tw.get("photos") or []]
        vid = None
        if tw.get("video"):
            mp4 = [v for v in tw["video"].get("variants", []) if "mp4" in v.get("type", "")]
            vid = mp4[-1]["src"] if mp4 else None
        u = tw.get("user") or {}
        return to_item({
            "id": tw["id_str"], "text": tw.get("text", ""), "name": u.get("name"), "handle": u.get("screen_name"),
            "created_at": parse_time(tw.get("created_at")), "likes": tw.get("favorite_count", 0),
            "rts": 0, "replies": tw.get("conversation_count", 0), "views": 0, "bookmarks": 0,
            "photos": photos, "video": vid, "video_thumb": (tw.get("video") or {}).get("poster"),
        }, "manual", "手工贴链")
