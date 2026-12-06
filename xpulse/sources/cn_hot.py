"""中文热榜：抖音 / 知乎 / 微博 / B站 / 小红书（国内源默认直连不走海外代理 + 小红书免登回退）."""
from __future__ import annotations

import platform
import random
import time
from pathlib import Path
from urllib.parse import quote

from .. import config
from ..util import client, parse_heat


def _item(source, label, ext, title, url, heat, image=None, content="", author=None, published=None, metrics=None):
    return {
        "id": f"{source}:{ext}", "source": source, "source_label": label, "ext_id": str(ext),
        "title": title, "content": content or title, "author": author or label, "author_handle": source,
        "url": url, "image": image, "video": None, "heat": int(heat or 0), "metrics": metrics or {},
        "published_at": published or time.time(), "extra": {},
    }


def _hot_ts(raw_ts: float | None, rank: int) -> float:
    """热榜条目都是「当下在榜」：保留真实时间，但不超过 12h 前，避免在「近 24h」里被误过滤。"""
    now = time.time()
    floor = now - (3600 + rank * 600)
    if not raw_ts or raw_ts < now - 12 * 3600:
        return floor
    return raw_ts


async def douyin_hot() -> list[dict]:
    async with client(trust_env=False, headers={"Referer": "https://www.douyin.com/"}) as c:
        r = await c.get("https://www.douyin.com/aweme/v1/web/hot/search/list/",
                        params={"device_platform": "webapp", "aid": "6383", "channel": "channel_pc_web"})
        words = ((r.json().get("data") or {}).get("word_list")) or []
    out = []
    for i, w in enumerate(words):
        cover = ((w.get("word_cover") or {}).get("url_list") or [None])[0]
        word = w.get("word", "")
        out.append(_item("douyin_hot", "抖音热榜", w.get("sentence_id") or word, f"【抖音热榜】{word}",
                         f"https://www.douyin.com/search/{quote(word)}", w.get("hot_value"), cover,
                         published=_hot_ts(w.get("event_time"), i), metrics={"rank": i + 1}))
    return out


async def zhihu_hot() -> list[dict]:
    async with client(trust_env=False) as c:
        r = await c.get("https://api.zhihu.com/topstory/hot-lists/total", params={"limit": 50})
        data = r.json().get("data") or []
    out = []
    for i, d in enumerate(data):
        t = d.get("target") or {}
        qid = t.get("id")
        thumb = ((d.get("children") or [{}])[0]).get("thumbnail") or None
        out.append(_item("zhihu_hot", "知乎热榜", qid, f"【知乎热榜】{t.get('title', '')}",
                         f"https://www.zhihu.com/question/{qid}", parse_heat(d.get("detail_text")), thumb,
                         content=t.get("excerpt") or t.get("title", ""),
                         published=_hot_ts(t.get("created"), i),
                         metrics={"rank": i + 1, "answers": t.get("answer_count", 0), "followers": t.get("follower_count", 0)}))
    return out


async def weibo_hot() -> list[dict]:
    async with client(trust_env=False, headers={"Referer": "https://weibo.com/"}) as c:
        r = await c.get("https://weibo.com/ajax/side/hotSearch")
        data = ((r.json().get("data") or {}).get("realtime")) or []
    out = []
    for i, d in enumerate(data):
        if d.get("is_ad"):
            continue
        w = d.get("word") or d.get("note", "")
        out.append(_item("weibo_hot", "微博热搜", w, f"【微博热搜】{w}", f"https://s.weibo.com/weibo?q=%23{quote(w)}%23",
                         d.get("num"), content=d.get("note") or w, published=_hot_ts(None, i),
                         metrics={"rank": i + 1, "label": d.get("label_name")}))
    return out


async def bili_hot() -> list[dict]:
    async with client(trust_env=False, headers={"Referer": "https://www.bilibili.com/"}) as c:
        await c.get("https://www.bilibili.com/")
        r = await c.get("https://api.bilibili.com/x/web-interface/popular", params={"ps": 30, "pn": 1})
        j = r.json()
        if j.get("code") != 0:
            r = await c.get("https://api.bilibili.com/x/web-interface/ranking/v2", params={"rid": 0, "type": "all"})
            j = r.json()
        lst = (j.get("data") or {}).get("list") or []
    out = []
    for i, v in enumerate(lst):
        st = v.get("stat") or {}
        heat = st.get("view", 0) + st.get("like", 0) * 10 + st.get("favorite", 0) * 20
        out.append(_item("bili_hot", "B站热门", v.get("bvid"), f"【B站热门】{v.get('title', '')}",
                         f"https://www.bilibili.com/video/{v.get('bvid')}", heat, v.get("pic"),
                         content=v.get("desc") or v.get("title", ""), author=(v.get("owner") or {}).get("name"),
                         published=_hot_ts(v.get("pubdate"), i),
                         metrics={"views": st.get("view", 0), "likes": st.get("like", 0),
                                  "bookmarks": st.get("favorite", 0), "replies": st.get("reply", 0)}))
    return out


def _chrome_exe() -> str | None:
    if platform.system() == "Darwin":
        p = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        return p if Path(p).exists() else None
    for cand in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if Path(cand).exists():
            return cand
    return None


async def _xhs_explore() -> list[dict]:
    from playwright.async_api import async_playwright
    from .x_source import cdp_alive

    url = config.get()["x"]["cdp_url"]
    use_cdp = await cdp_alive(url)
    notes = []
    async with async_playwright() as p:
        if use_cdp:
            b = await p.chromium.connect_over_cdp(url)
            ctx = b.contexts[0]
            page = await ctx.new_page()
        else:
            exe = _chrome_exe()
            kw = {"headless": True, "args": ["--no-proxy-server"]}
            if exe:
                kw["executable_path"] = exe
            b = await p.chromium.launch(**kw)
            ctx = await b.new_context(user_agent=config.UA, viewport={"width": 1440, "height": 900})
            page = await ctx.new_page()
        try:
            await page.goto("https://www.xiaohongshu.com/explore", wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(random.randint(3000, 4500))
            await page.mouse.wheel(0, 1800)
            await page.wait_for_timeout(1800)
            notes = await page.evaluate("""() => [...document.querySelectorAll('section.note-item')].map(s => {
                const a = s.querySelector('a.cover') || s.querySelector('a[href*="/explore/"]');
                const img = s.querySelector('img');
                const t = s.querySelector('.title span, .title, a.title');
                const au = s.querySelector('.author .name, .name');
                const like = s.querySelector('.like-wrapper .count, .count');
                return {href: a ? a.href : '', img: img ? img.src : '', title: t ? t.innerText : '',
                        author: au ? au.innerText : '', like: like ? like.innerText : '0'};
            })""")
        finally:
            await page.close()
            if not use_cdp:
                await b.close()
    out = []
    for i, n in enumerate(notes):
        if not n["href"] or not n["title"]:
            continue
        nid = n["href"].rstrip("/").split("/")[-1].split("?")[0]
        out.append(_item("xhs_hot", "小红书热门", nid, f"【小红书】{n['title']}", n["href"], parse_heat(n["like"]) * 20,
                         n["img"], author=n["author"], published=_hot_ts(None, i),
                         metrics={"likes": parse_heat(n["like"]), "rank": i + 1}))
    return out


async def _xhs_hotboard() -> list[dict]:
    """免浏览器、免登录兜底：抓取小红书公开热搜榜。"""
    async with client(trust_env=False, timeout=15) as c:
        r = await c.get("https://uapis.cn/api/v1/misc/hotboard", params={"type": "xiaohongshu"})
        r.raise_for_status()
        lst = r.json().get("list") or []
    out = []
    for i, d in enumerate(lst):
        title = d.get("title") or ""
        if not title:
            continue
        url = d.get("url") or f"https://www.xiaohongshu.com/search_result?keyword={quote(title)}"
        out.append(_item("xhs_hot", "小红书热门", f"hb_{i}_{title[:12]}", f"【小红书】{title}", url,
                         parse_heat(d.get("hot_value")) or max(10000, (50 - i) * 50000),
                         d.get("cover") or None, published=_hot_ts(None, i), metrics={"rank": i + 1}))
    return out


async def xhs_hot() -> list[dict]:
    """小红书热门：优先抓探索页实拍图文（直连不走代理），无结果则自动回退热搜榜接口。"""
    try:
        items = await _xhs_explore()
        if items:
            return items
    except Exception:
        pass
    return await _xhs_hotboard()
