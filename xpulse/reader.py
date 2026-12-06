"""类 Firecrawl 干净网页正文无损提取引擎（免 Key）。

优先走 Jina Reader (https://r.jina.ai/<url>) 直接获取干净 Markdown（支持 JS 渲染页、微信公众号、Substack、Medium、GitHub）；
失败时自动回退本地智能正文提取（优先识别微信 #js_content / <article> / <main> 并剔除导航与脚本噪音）。
"""
from __future__ import annotations

import re

from . import config
from .util import client, strip_html


def _local_extract(html: str, url: str) -> dict:
    m_title = re.search(r"<meta[^>]+property=[\"']og:title[\"'][^>]+content=[\"']([^\"']+)[\"']", html, re.I)
    if not m_title:
        m_title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    title = strip_html(m_title.group(1)) if m_title else url[:80]

    # 优先提取微信公众号 #js_content 或 <article> / <main>
    body_html = html
    for pat in (
        r"<div[^>]+id=[\"']js_content[\"'][^>]*>(.*?)</div>\s*<script",
        r"<article[^>]*>(.*?)</article>",
        r"<main[^>]*>(.*?)</main>",
    ):
        m = re.search(pat, html, re.I | re.S)
        if m and len(m.group(1)) > 200:
            body_html = m.group(1)
            break

    # 剔除导航、页脚、侧边栏、脚本、样式
    body_html = re.sub(r"<(script|style|nav|footer|aside|header|noscript|svg)[^>]*>.*?</\1>", "", body_html, flags=re.I | re.S)
    # 保留段落与标题换行
    body_html = re.sub(r"</(p|div|h1|h2|h3|h4|li|blockquote|section)>", "\n\n", body_html, flags=re.I)
    body_html = re.sub(r"<br\s*/?>", "\n", body_html, flags=re.I)
    text = strip_html(body_html)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    imgs = re.findall(r"<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"']([^\"']+)[\"']", html, re.I)
    return {"title": title[:160], "markdown": text[:8000], "images": imgs[:4], "via": "local"}


async def fetch_clean_markdown(url: str) -> dict:
    """将任意网页 URL 提取为干净的标题 + Markdown 正文 + 首图（本地极速正文提取优先，JS 页自动走 Jina Reader）。"""
    u = (url or "").strip()
    if not u:
        return {"title": "", "markdown": "", "images": [], "via": "empty"}
    px = config.active_proxy()

    # 1) 本地极速正文提取（微信公众号 #js_content / <article> / <main>，国内秒开 <1s）
    try:
        async with client(timeout=8) as c:
            r = await c.get(u)
            if r.status_code == 200:
                loc = _local_extract(r.text, u)
                if len(loc.get("markdown") or "") >= 180:
                    return loc
    except Exception:
        pass

    # 2) Jina Reader 兜底（免 Key、支持 JS 渲染与海外文章）
    for proxy_opt in (px, None):
        kw = {"timeout": 10, "headers": {"Accept": "text/plain", "X-Return-Format": "markdown"}}
        if proxy_opt:
            kw["proxy"] = proxy_opt
        try:
            async with client(**kw) as c:
                r = await c.get(f"https://r.jina.ai/{u}")
                if r.status_code == 200 and len(r.text.strip()) > 120:
                    raw = r.text.strip()
                    m_t = re.search(r"^Title:\s*(.+)$", raw, re.M)
                    title = m_t.group(1).strip() if m_t else u[:80]
                    body = re.sub(r"^(?:Title|URL Source|Published Time|Markdown Content):.*\n?", "", raw, flags=re.M).strip()
                    imgs = re.findall(r"!\[[^\]]*\]\((https?://[^)]+)\)", body)
                    return {"title": title[:160], "markdown": body[:8000], "images": imgs[:4], "via": "jina"}
        except Exception:
            continue
    return {"title": u[:80], "markdown": "", "images": [], "via": "failed"}
