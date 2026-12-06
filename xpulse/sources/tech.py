"""科技 & 欧美高 RPM 源：GitHub Trending / GitHub 蓝海新星 / HN / Show HN / Reddit / Product Hunt / RSS."""
from __future__ import annotations

import asyncio
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from .. import config
from ..util import client, parse_heat, parse_time, short_hash, strip_html

BADGE_PAT = re.compile(
    r"(shields\.io|badge|travis-ci|circleci|codecov|coveralls|github\.com/.*/workflows|star-history|"
    r"komarev\.com|visitor-badge|img\.shields|badgen\.net|buymeacoffee|ko-fi|patreon|sponsor|vercel\.com/button)",
    re.I,
)


async def _readme_image(c, full: str) -> str | None:
    """尝试从 GitHub README 中提取第一张真实截图/GIF（跳过 badge 图标），替代纯白 OG 卡。"""
    for branch in ("main", "master"):
        try:
            r = await c.get(f"https://raw.githubusercontent.com/{full}/{branch}/README.md", timeout=6)
            if r.status_code != 200:
                continue
            md = r.text[:12000]
            imgs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", md) + re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', md)
            for u in imgs:
                u = u.strip()
                if not u or u.startswith("data:") or BADGE_PAT.search(u):
                    continue
                if u.lower().endswith(".svg") or ".svg?" in u.lower():
                    continue
                if not u.startswith(("http://", "https://")):
                    u = f"https://raw.githubusercontent.com/{full}/{branch}/{u.lstrip('./')}"
                elif "github.com/" in u and "/blob/" in u:
                    u = u.replace("github.com/", "raw.githubusercontent.com/").replace("/blob/", "/")
                return u
            return None
        except Exception:
            continue
    return None


def _gh_item(source, label, full, desc, stars, heat, lang=None, published=None, extra_metrics=None, img=None):
    is_og = not img
    return {
        "id": f"{source}:{full}", "source": source, "source_label": label, "ext_id": full,
        "title": f"{full.split('/')[-1]}：{desc or full}", "content": desc or full,
        "author": full.split("/")[0], "author_handle": full.split("/")[0],
        "url": f"https://github.com/{full}",
        "image": img or f"https://opengraph.githubassets.com/1/{full}",
        "video": None, "heat": int(heat), "metrics": {"stars": stars, "lang": lang, **(extra_metrics or {})},
        "published_at": published or time.time(),
        "extra": {"repo": full, "is_gh_og": is_og},
    }


async def github_trending() -> list[dict]:
    async with client() as c:
        html = (await c.get("https://github.com/trending?since=daily")).text
        rows = []
        for idx, art in enumerate(re.findall(r'<article class="Box-row">(.*?)</article>', html, re.S)):
            m = re.search(r'<h2[^>]*>\s*<a[^>]*href="/([^"]+)"', art, re.S)
            if not m:
                continue
            full = m.group(1).strip()
            desc = re.search(r'<p class="col-9[^"]*">(.*?)</p>', art, re.S)
            today = re.search(r"([\d,]+)\s+stars (?:today|this week)", art)
            total = re.search(rf'href="/{re.escape(full)}/stargazers"[^>]*>.*?</svg>\s*([\d,]+)', art, re.S)
            lang = re.search(r'itemprop="programmingLanguage">([^<]+)<', art)
            t = parse_heat(today.group(1)) if today else 0
            rows.append((idx, full, strip_html(desc.group(1)) if desc else "",
                         parse_heat(total.group(1)) if total else 0, t, lang.group(1) if lang else None))
        # 并发抓前 12 个仓库的 README 实拍图
        imgs = [None] * len(rows)
        if config.get()["github"].get("fetch_readme_img", True):
            got = await asyncio.gather(*(_readme_image(c, r[1]) for r in rows[:12]), return_exceptions=True)
            for i, g in enumerate(got):
                if isinstance(g, str):
                    imgs[i] = g
    # GitHub Trending 没有精确发布时间：用 3h~10h 前的梯次时间，避免霸占「按最新发布」顶部
    base_ts = time.time() - 3 * 3600
    out = []
    for (idx, full, desc, total, t, lang), im in zip(rows, imgs):
        out.append(_gh_item("github_trending", "GitHub 热榜", full, desc, total, t * 100, lang,
                            published=base_ts - idx * 1200, extra_metrics={"stars_today": t}, img=im))
    return out


async def github_new() -> list[dict]:
    cfg = config.get()["github"]
    since = (datetime.now(timezone.utc) - timedelta(days=cfg["new_days"])).strftime("%Y-%m-%d")
    headers = {"Accept": "application/vnd.github+json"}
    if cfg.get("token"):
        headers["Authorization"] = f"Bearer {cfg['token']}"
    async with client(headers=headers) as c:
        r = await c.get("https://api.github.com/search/repositories",
                        params={"q": f"created:>{since} stars:>{cfg['new_min_stars']}", "sort": "stars",
                                "order": "desc", "per_page": 25})
        r.raise_for_status()
        repos = r.json().get("items") or []
        imgs = [None] * len(repos)
        if cfg.get("fetch_readme_img", True):
            got = await asyncio.gather(*(_readme_image(c, rp["full_name"]) for rp in repos[:10]), return_exceptions=True)
            for i, g in enumerate(got):
                if isinstance(g, str):
                    imgs[i] = g
    out = []
    for rp, im in zip(repos, imgs):
        created = parse_time(rp.get("created_at"))
        days = max((time.time() - created) / 86400, 0.5)
        stars = rp.get("stargazers_count", 0)
        out.append(_gh_item("github_new", "GitHub 蓝海新星", rp["full_name"], rp.get("description") or "",
                            stars, stars / days * 100, rp.get("language"), published=created,
                            extra_metrics={"stars_per_day": int(stars / days)}, img=im))
    return out


async def _hn(tags: str, source: str, label: str, extra: dict | None = None) -> list[dict]:
    async with client() as c:
        r = await c.get("https://hn.algolia.com/api/v1/search", params={"tags": tags, "hitsPerPage": 30, **(extra or {})})
        hits = r.json().get("hits") or []
    out = []
    for h in hits:
        oid = h["objectID"]
        out.append({
            "id": f"hn:{oid}", "source": source, "source_label": label, "ext_id": oid,
            "title": h.get("title") or "", "content": strip_html(h.get("story_text") or "") or h.get("title", ""),
            "author": h.get("author"), "author_handle": h.get("author"),
            "url": h.get("url") or f"https://news.ycombinator.com/item?id={oid}", "image": None, "video": None,
            "heat": (h.get("points") or 0) * 50 + (h.get("num_comments") or 0) * 80,
            "metrics": {"likes": h.get("points") or 0, "replies": h.get("num_comments") or 0},
            "published_at": h.get("created_at_i") or time.time(),
            "extra": {"hn": f"https://news.ycombinator.com/item?id={oid}"},
        })
    return out


async def hn_front() -> list[dict]:
    return await _hn("front_page", "hn_front", "Hacker News")


async def show_hn() -> list[dict]:
    return await _hn("show_hn", "show_hn", "Show HN",
                     {"numericFilters": f"created_at_i>{int(time.time()) - 3 * 86400},points>30"})


async def reddit_ai() -> list[dict]:
    """欧美高 RPM 源：Reddit r/LocalLLaMA, r/artificial, r/SideProject 热门贴（无需登录）."""
    subs = config.get().get("reddit", {}).get("subreddits") or ["LocalLLaMA", "artificial", "SideProject"]
    out = []
    async with client(headers={"User-Agent": "xpulse-bot/1.0 (by /u/xpulse)"}) as c:
        for sub in subs:
            try:
                r = await c.get(f"https://www.reddit.com/r/{sub}/hot.json", params={"limit": 15}, timeout=15)
                if r.status_code != 200:
                    continue
                posts = (r.json().get("data") or {}).get("children") or []
            except Exception:
                continue
            for p in posts:
                d = p.get("data") or {}
                if d.get("stickied"):
                    continue
                img = None
                preview = (((d.get("preview") or {}).get("images") or [{}])[0].get("source") or {}).get("url")
                if preview:
                    img = preview.replace("&amp;", "&")
                elif (d.get("thumbnail") or "").startswith("http"):
                    img = d["thumbnail"]
                pid = d.get("id")
                out.append({
                    "id": f"reddit:{pid}", "source": "reddit_ai", "source_label": f"r/{sub}", "ext_id": str(pid),
                    "title": d.get("title") or "", "content": (d.get("selftext") or d.get("title") or "")[:1000],
                    "author": f"u/{d.get('author')}", "author_handle": f"r/{sub}",
                    "url": f"https://www.reddit.com{d.get('permalink', '')}",
                    "image": img, "video": None,
                    "heat": (d.get("score") or 0) * 40 + (d.get("num_comments") or 0) * 60,
                    "metrics": {"likes": d.get("score") or 0, "replies": d.get("num_comments") or 0},
                    "published_at": d.get("created_utc") or time.time(),
                    "extra": {"subreddit": sub, "target_url": d.get("url")},
                })
    return out


async def producthunt() -> list[dict]:
    """Product Hunt 每日新品（RSS，免 API）."""
    out = []
    async with client() as c:
        r = await c.get("https://www.producthunt.com/feed", timeout=15)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for i, e in enumerate(root.findall(".//atom:entry", ns)[:25]):
        def g(tag):
            el = e.find(tag, ns)
            return (el.text or "") if el is not None else ""
        title = strip_html(g("atom:title"))
        le = e.find("atom:link", ns)
        link = le.get("href") if le is not None else ""
        body = g("atom:content") or g("atom:summary")
        au = e.find("atom:author/atom:name", ns)
        out.append({
            "id": f"ph:{short_hash(link or title)}", "source": "producthunt", "source_label": "Product Hunt",
            "ext_id": short_hash(link or title), "title": f"【PH】{title}",
            "content": strip_html(body)[:800], "author": au.text if au is not None else "Product Hunt",
            "author_handle": "producthunt", "url": link, "image": _first_img(body), "video": None,
            "heat": max(100, (30 - i) * 150), "metrics": {"rank": i + 1},
            "published_at": parse_time(g("atom:published") or g("atom:updated")), "extra": {},
        })
    return out


def _first_img(html: str) -> str | None:
    m = re.search(r'<img[^>]+src="([^"]+)"', html or "")
    return m.group(1) if m else None


async def rss() -> list[dict]:
    out = []
    async with client() as c:
        for feed in config.get()["rss"]["feeds"]:
            try:
                xml = (await c.get(feed["url"])).content
                root = ET.fromstring(xml)
            except Exception:
                continue
            ns = {"atom": "http://www.w3.org/2005/Atom", "content": "http://purl.org/rss/1.0/modules/content/",
                  "media": "http://search.yahoo.com/mrss/"}
            entries = root.findall(".//item") or root.findall(".//atom:entry", ns)
            for e in entries[:25]:
                def g(tag):
                    el = e.find(tag, ns)
                    return (el.text or "") if el is not None else ""
                title = strip_html(g("title") or g("atom:title"))
                link = g("link")
                if not link:
                    le = e.find("atom:link", ns)
                    link = le.get("href") if le is not None else ""
                body = g("content:encoded") or g("description") or g("atom:summary") or g("atom:content")
                img = None
                enc = e.find("enclosure")
                if enc is not None and "image" in (enc.get("type") or ""):
                    img = enc.get("url")
                mt = e.find("media:content", ns)
                if mt is None:
                    mt = e.find("media:thumbnail", ns)
                img = img or (mt.get("url") if mt is not None else None) or _first_img(body)
                out.append({
                    "id": f"rss:{short_hash(link or title)}", "source": "rss", "source_label": feed["name"],
                    "ext_id": short_hash(link or title), "title": f"【{feed['name']}】{title}",
                    "content": strip_html(body)[:800], "author": feed["name"], "author_handle": "rss",
                    "url": link, "image": img, "video": None, "heat": 0, "metrics": {},
                    "published_at": parse_time(g("pubDate") or g("atom:published") or g("atom:updated")),
                    "extra": {},
                })
    return out
