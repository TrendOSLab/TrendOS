"""桌面一键备发：用 9222 Chrome（已登录各平台创作者后台）自动上传视频、填标题正文。
绝不自动点击「发布」——最后一步由人确认。"""
from __future__ import annotations

from pathlib import Path

from . import config

PLATFORMS = {
    "douyin": ("抖音", "https://creator.douyin.com/creator-micro/content/upload"),
    "xhs": ("小红书", "https://creator.xiaohongshu.com/publish/publish?source=official&from=tab_switch"),
    "channels": ("视频号", "https://channels.weixin.qq.com/platform/post/create"),
    "youtube": ("YouTube", "https://www.youtube.com/upload"),
}


_pw = None


async def _playwright():
    global _pw
    if _pw is None:
        from playwright.async_api import async_playwright
        _pw = await async_playwright().start()
    return _pw


async def _type_into(page, selectors: list[str], text: str) -> bool:
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            await loc.wait_for(state="visible", timeout=8000)
            await loc.click()
            try:
                await loc.fill(text)
            except Exception:
                await page.keyboard.insert_text(text)
            return True
        except Exception:
            continue
    return False


async def prepare(platform: str, video_path: Path, title: str, desc: str, cover: Path | None = None) -> str:
    from playwright.async_api import async_playwright
    from .sources.x_source import cdp_alive

    name, url = PLATFORMS[platform]
    cdp = config.get()["publish"]["cdp_url"]
    if not await cdp_alive(cdp):
        raise RuntimeError("Chrome 9222 未启动：运行 ./start_chrome.sh 并在其中登录各平台创作者后台")
    pw = await _playwright()
    browser = await pw.chromium.connect_over_cdp(cdp)
    ctx = browser.contexts[0]
    page = await ctx.new_page()
    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(4000)
    if platform == "xhs":  # 切到「上传视频」tab
        try:
            await page.get_by_text("上传视频", exact=True).first.click(timeout=5000)
        except Exception:
            pass
    file_input = page.locator("input[type=file]").first
    try:
        await file_input.wait_for(state="attached", timeout=20000)
    except Exception:
        return f"{name}：页面已打开，但没找到上传控件（可能未登录），请手动处理"
    await file_input.set_input_files(str(video_path))
    await page.wait_for_timeout(8000)
    steps = [f"已上传 {video_path.name}"]
    title_sel = {
        "douyin": ["input[placeholder*='标题']", ".editor-kit-root-container [contenteditable=true]"],
        "xhs": ["input[placeholder*='标题']", "input.d-text"],
        "channels": ["input[placeholder*='标题']", "input.weui-desktop-form__input"],
        "youtube": ["#title-textarea #textbox", "ytcp-social-suggestions-textbox#title-textarea #textbox"],
    }[platform]
    desc_sel = {
        "douyin": [".zone-container[contenteditable=true]", "[data-placeholder*='简介'][contenteditable=true]", "[contenteditable=true]"],
        "xhs": ["#post-textarea", ".ql-editor", "[contenteditable=true]"],
        "channels": [".input-editor[contenteditable]", "[contenteditable=true]"],
        "youtube": ["#description-textarea #textbox"],
    }[platform]
    if await _type_into(page, title_sel, title):
        steps.append("已填标题")
    if desc and await _type_into(page, desc_sel, desc):
        steps.append("已填正文")
    await page.bring_to_front()
    # 不 close browser / page：留给人工检查后点发布
    return f"{name}：" + "，".join(steps) + "。⚠️ 请在 Chrome 中检查后手动点击发布"
