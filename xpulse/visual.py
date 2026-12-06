"""真实配图工坊：为无图/白底 OG 卡片自动抓取真实页面配图或网页首屏截图。"""
from __future__ import annotations

import platform
import re
from pathlib import Path

from . import config, db
from .sources.tech import _readme_image
from .sources.x_source import cdp_alive
from .util import client, short_hash


def _system_chrome() -> str | None:
    if platform.system() == "Darwin":
        p = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        return p if Path(p).exists() else None
    for cand in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if Path(cand).exists():
            return cand
    return None


async def _og_image(url: str) -> str | None:
    try:
        async with client(timeout=12) as c:
            html = (await c.get(url)).text[:30000]
        for prop in ("og:image", "twitter:image"):
            m = (re.search(rf'<meta[^>]+(?:property|name)=["\']{prop}["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
                 or re.search(rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']{prop}["\']', html, re.I))
            if m and m.group(1).startswith("http"):
                return m.group(1)
    except Exception:
        pass
    return None


async def screenshot_url(url: str, out: Path) -> Path:
    from playwright.async_api import async_playwright

    cdp = config.get()["x"]["cdp_url"]
    use_cdp = await cdp_alive(cdp)
    async with async_playwright() as p:
        if use_cdp:
            browser = await p.chromium.connect_over_cdp(cdp)
            ctx = browser.contexts[0] if browser.contexts else await browser.new_context(viewport={"width": 1280, "height": 720})
            page = await ctx.new_page()
            await page.set_viewport_size({"width": 1280, "height": 720})
        else:
            exe = _system_chrome()
            kw = {"headless": True}
            if exe:
                kw["executable_path"] = exe
            browser = await p.chromium.launch(**kw)
            page = await browser.new_page(viewport={"width": 1280, "height": 720})
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            await page.wait_for_timeout(2500)
            await page.screenshot(path=str(out), type="jpeg", quality=86)
        finally:
            await page.close()
            if not use_cdp:
                await browser.close()
    return out


async def capture_item(item_id: str, force_shot: bool = False) -> dict:
    it = db.one("SELECT * FROM items WHERE id=?", (item_id,))
    if not it:
        raise KeyError(item_id)
    extra = it["extra"] if isinstance(it.get("extra"), dict) else {}
    new_img: str | None = None
    method = "screenshot"

    if not force_shot:
        # 1) GitHub 仓库优先抓 README 实拍/GIF
        repo = extra.get("repo")
        if repo:
            async with client(timeout=10) as c:
                new_img = await _readme_image(c, repo)
                if new_img:
                    method = "readme"
        # 2) 其他网页先试 og:image
        if not new_img and it.get("url") and not it.get("image"):
            og = await _og_image(it["url"])
            if og and "opengraph.githubassets" not in og:
                new_img = og
                method = "og"

    # 3) 网页首屏真实截屏
    if not new_img:
        if not it.get("url"):
            raise RuntimeError("该素材没有可用链接")
        fname = f"shot_{short_hash(item_id)}.jpg"
        out = config.MEDIA / fname
        await screenshot_url(it["url"], out)
        new_img = f"/files/media/{fname}"
        method = "screenshot"

    extra["custom_image"] = True
    extra["is_gh_og"] = False
    extra["visual_method"] = method
    detail = it.get("score_detail") if isinstance(it.get("score_detail"), dict) else {}
    if detail:
        old_v = detail.get("visual", 4)
        detail["visual"] = 16
        new_score = min(100, (it.get("score") or 0) + max(0, 16 - old_v))
    else:
        new_score = it.get("score") or 0
    db.exe("UPDATE items SET image=?, extra=?, score=?, score_detail=? WHERE id=?",
           (new_img, db.dumps(extra), new_score, db.dumps(detail), item_id))
    return {"ok": True, "image": new_img, "method": method, "score": new_score}
