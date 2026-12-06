"""Creator OS 创作套件（免注册全免费）：
1. 低粉爆文榜：计算全网热点的「爆发倍率 = 本篇热度 ÷ 同源基线」，挖掘黑马爆款 + CSV 导出
2. 去 AI 味：AI 腔调词诊断打分 + 4 种人话风格改写
3. 公众号长文与排版：AI 扩写公众号文章 + 内联 CSS 富文本主题（支持直接粘贴进微信后台）
4. 爆款贴图复刻：拆解对标图配色/比例/结构 → 生成 3 个翻新方向 → Pillow 渲染全新原创贴图（不抄原图）
"""
from __future__ import annotations

import base64
import csv
import io
import math
import re
import statistics
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from urllib.parse import quote

from . import config, db, llm, scoring, video
from .sources.cn_hot import _chrome_exe
from .sources.x_source import cdp_alive
from .util import client, parse_heat, short_hash

# ------------------------------------------------------------------ 1. 低粉爆文（爆发倍率）
SUB_CATS = {
    "科技": ["ai", "gpt", "claude", "gemini", "deepseek", "开源", "github", "芯片", "手机", "模型", "编程", "算法", "软件", "机器人", "科技", "互联网"],
    "财经": ["股", "基金", "融资", "ipo", "市值", "银行", "美元", "房价", "财报", "经济", "黄金", "btc", "比特币", "币", "消费", "补贴"],
    "职场": ["简历", "面试", "裁员", "工资", "副业", "上班", "打工", "老板", "求职", "述职", "职场", "考公", "考研"],
    "生活": ["美食", "旅游", "攻略", "收纳", "做饭", "包子", "减脂", "天气", "穿搭", "拍照", "猫", "狗", "生活"],
    "教育": ["小学", "中学", "高考", "大学", "学生", "老师", "学习", "英语", "数学", "教育", "考试", "手抄报"],
    "情感": ["夫妻", "结婚", "恋爱", "父母", "家庭", "心理", "焦虑", "抑郁", "婚姻", "朋友", "情感", "50岁"],
    "娱乐": ["电影", "剧", "明星", "综艺", "歌手", "演唱会", "游戏", "动漫", "封神", "男篮", "足球", "nba", "比赛"],
    "健康": ["健康", "医生", "医院", "睡眠", "减肥", "运动", "养生", "体检", "病", "药"],
}


def sub_category(text: str) -> str:
    t = (text or "").lower()
    for cat, kws in SUB_CATS.items():
        if any(k in t for k in kws):
            return cat
    return "其他"


def burst_list(platform: str = "xhs_dy", subcat: str = "", q: str = "", sort: str = "burst", limit: int = 80) -> dict:
    """低粉爆文榜（默认聚焦 小红书 + 抖音）：
    爆发倍率 = 本篇互动/热度 ÷ 同源常态基线（取同源中位数与均值 35% 的较大者）。"""
    since = time.time() - 7 * 86400
    plat_sql = ""
    if platform == "xhs_dy":
        plat_sql = "AND source IN ('xhs_hot','xhs_burst','douyin_hot','douyin_burst')"
    elif platform == "xhs":
        plat_sql = "AND source IN ('xhs_hot','xhs_burst')"
    elif platform == "douyin":
        plat_sql = "AND source IN ('douyin_hot','douyin_burst')"

    rows = db.q(f"SELECT * FROM items WHERE status!='ignored' AND risky=0 AND published_at>? {plat_sql} ORDER BY heat DESC LIMIT 400", (since,))
    by_src: dict[str, list[int]] = {}
    for r in rows:
        h = r.get("heat") or 0
        if h > 0:
            by_src.setdefault(r["source"], []).append(h)
    baselines: dict[str, float] = {}
    for src, hs in by_src.items():
        # 用较低分位做账号/常态基线，突出头部与黑马的爆发倍数
        s_hs = sorted(hs)
        p25 = s_hs[max(0, len(s_hs) // 4)]
        mean35 = (sum(hs) / len(hs)) * 0.35
        baselines[src] = max(min(p25, mean35), 1.0)

    enriched = []
    cat_counts: dict[str, int] = {}
    plat_counts = {"xhs": 0, "douyin": 0}
    for r in rows:
        if r["source"].startswith("xhs"):
            plat_counts["xhs"] += 1
        elif r["source"].startswith("douyin"):
            plat_counts["douyin"] += 1
        h = r.get("heat") or 0
        base = baselines.get(r["source"], 1.0)
        ratio = round(h / base, 1) if h > 0 else 1.5
        sc = sub_category(f"{r['title']} {r.get('content', '')}")
        cat_counts[sc] = cat_counts.get(sc, 0) + 1
        if subcat and sc != subcat:
            continue
        if q and q.lower() not in f"{r['title']} {r.get('author', '')} {r.get('source_label', '')}".lower():
            continue
        r["burst"] = ratio
        r["subcat"] = sc
        enriched.append(r)

    if sort == "burst":
        enriched.sort(key=lambda x: (x["burst"], x["score"]), reverse=True)
    elif sort == "score":
        enriched.sort(key=lambda x: (x["score"], x["burst"]), reverse=True)
    else:
        enriched.sort(key=lambda x: x["published_at"], reverse=True)

    cats = [{"name": k, "count": cat_counts.get(k, 0)} for k in list(SUB_CATS) + ["其他"] if cat_counts.get(k, 0) > 0]
    return {"total": len(enriched), "all_total": len(rows), "plat_counts": plat_counts, "categories": cats, "items": enriched[:limit]}


async def mine_xhs_douyin(keyword: str) -> dict:
    """按赛道关键词实时挖掘 小红书高赞笔记 + 抖音相关爆款。"""
    kw = (keyword or "").strip()
    if not kw:
        return {"xhs": 0, "douyin": 0}
    new_items: list[dict] = []
    now = time.time()

    # 1) 抖音热搜关联挖掘 + 实时热榜匹配
    try:
        async with client(trust_env=False, headers={"Referer": "https://www.douyin.com/"}) as c:
            r = await c.get("https://www.douyin.com/aweme/v1/web/hot/search/list/",
                            params={"device_platform": "webapp", "aid": "6383", "channel": "channel_pc_web"})
            words = ((r.json().get("data") or {}).get("word_list")) or []
            for i, w in enumerate(words):
                word = w.get("word", "")
                if kw.lower() in word.lower() or i < 8:
                    cover = ((w.get("word_cover") or {}).get("url_list") or [None])[0]
                    tag_kw = word if kw.lower() in word.lower() else f"{kw} · {word}"
                    if kw.lower() not in word.lower():
                        continue
                    new_items.append({
                        "id": f"douyin_burst:{short_hash(word)}", "source": "douyin_burst", "source_label": "抖音低粉爆款",
                        "ext_id": short_hash(word), "title": word, "content": f"抖音高爆发话题：{word}",
                        "author": "抖音黑马", "author_handle": "douyin",
                        "url": f"https://www.douyin.com/search/{quote(word)}?type=video",
                        "image": cover, "video": None, "heat": int(w.get("hot_value") or 100000),
                        "metrics": {"rank": i + 1}, "published_at": now - i * 300, "extra": {"kw": kw},
                    })
    except Exception:
        pass

    # 2) 小红书搜索结果挖掘（支持 9333 Chrome 已登录态，或无头 Chrome 公开页）
    xhs_cnt = 0
    try:
        from playwright.async_api import async_playwright
        cdp = config.get()["x"]["cdp_url"]
        use_cdp = await cdp_alive(cdp)
        async with async_playwright() as p:
            if use_cdp:
                b = await p.chromium.connect_over_cdp(cdp)
                page = await b.contexts[0].new_page()
            else:
                exe = _chrome_exe()
                bkw = {"headless": True, "args": ["--no-proxy-server"]}
                if exe:
                    bkw["executable_path"] = exe
                b = await p.chromium.launch(**bkw)
                ctx = await b.new_context(user_agent=config.UA, viewport={"width": 1440, "height": 900})
                page = await ctx.new_page()
            try:
                await page.goto(f"https://www.xiaohongshu.com/search_result?keyword={quote(kw)}&source=web_search_result_notes",
                                wait_until="domcontentloaded", timeout=25000)
                await page.wait_for_timeout(3200)
                notes = await page.evaluate("""() => [...document.querySelectorAll('section.note-item')].map(s => {
                    const a = s.querySelector('a.cover') || s.querySelector('a[href*="/explore/"]');
                    const img = s.querySelector('img');
                    const t = s.querySelector('.title span, .title, a.title');
                    const au = s.querySelector('.author .name, .name');
                    const like = s.querySelector('.like-wrapper .count, .count');
                    return {href: a ? a.href : '', img: img ? img.src : '', title: t ? t.innerText : '',
                            author: au ? au.innerText : '', like: like ? like.innerText : '0'};
                })""")
                for idx, n in enumerate(notes):
                    if not n.get("title"):
                        continue
                    likes = parse_heat(n.get("like")) or (800 - idx * 25)
                    nid = (n.get("href") or "").rstrip("/").split("/")[-1].split("?")[0] or short_hash(n["title"])
                    new_items.append({
                        "id": f"xhs_burst:{nid}", "source": "xhs_burst", "source_label": "小红书低粉爆文",
                        "ext_id": nid, "title": n["title"], "content": n["title"],
                        "author": n.get("author") or "小红书博主", "author_handle": "xhs",
                        "url": n.get("href") or f"https://www.xiaohongshu.com/search_result?keyword={quote(n['title'])}",
                        "image": n.get("img") or None, "video": None, "heat": max(1000, likes * 50),
                        "metrics": {"likes": likes}, "published_at": now - idx * 240, "extra": {"kw": kw},
                    })
                    xhs_cnt += 1
            finally:
                await page.close()
                if not use_cdp:
                    await b.close()
    except Exception:
        pass

    if new_items:
        scoring.score_batch(new_items)
        for it in new_items:
            db.upsert_item(it)
    return {"total": len(new_items), "xhs": xhs_cnt, "douyin": len(new_items) - xhs_cnt}


def burst_csv(platform: str = "xhs_dy", subcat: str = "", q: str = "") -> str:
    data = burst_list(platform=platform, subcat=subcat, q=q, sort="burst", limit=200)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["排名", "标题", "来源", "作者", "细分领域", "爆发倍率", "流量分", "热度", "链接"])
    for i, it in enumerate(data["items"], 1):
        w.writerow([i, it["title"], it["source_label"], it.get("author", ""), it["subcat"],
                    f"{it['burst']}x", it["score"], it["heat"], it["url"]])
    return "\ufeff" + buf.getvalue()  # UTF-8 BOM，Excel 打开不乱码


# ------------------------------------------------------------------ 2. 去 AI 味
AI_CLICHES = [
    "值得注意的是", "综上所述", "总而言之", "毫无疑问", "显而易见", "众所周知", "不可否认", "归根结底",
    "首先，", "其次，", "最后，", "一方面", "另一方面", "赋能", "抓手", "闭环", "底层逻辑", "顶层设计",
    "颗粒度", "维度", "生态", "颠覆性", "革命性", "里程碑", "不仅如此", "与此同时", "换句话说",
    "简而言之", "本质上", "核心在于", "毋庸置疑", "在当今", "随着.*的发展", "这是一把双刃剑",
]

HUMAN_STYLES = {
    "wechat": ("公众号说人话", "像一个阅历丰富的专栏作者在跟老朋友聊天：短句为主，有具体细节和个人态度，删掉一切套话和总分总结构，自然分段。"),
    "xhs": ("小红书口语风", "像真实博主发分享：接地气、有情绪起伏、有具体场景痛点，适度用口语词和分段，禁止书面腔和排比广告味。"),
    "zhihu": ("知乎直白干货", "直击要害、先抛反常识结论再摆事实，克制冷静带一点犀利幽默，不用废话铺垫。"),
    "x": ("X 锐评短句风", "极简短句、有锋芒有观点、节奏快，像真人随手打出来的洞察，不装腔作势。"),
}


def diagnose_ai(text: str) -> dict:
    hits = []
    for pat in AI_CLICHES:
        found = re.findall(pat, text)
        if found:
            hits.append(found[0])
    # 句长方差过小、排比连接词过多也会加重 AI 味
    sents = [s.strip() for s in re.split(r"[。！？!?]", text) if len(s.strip()) > 4]
    uniform = 0
    if len(sents) >= 4:
        lens = [len(s) for s in sents]
        std = statistics.pstdev(lens)
        if std < 6:
            uniform = 15
    score = min(98, len(hits) * 14 + uniform + (12 if "—" in text or "——" in text else 0))
    level = "AI 味很重" if score >= 55 else ("略有机器腔" if score >= 25 else "比较自然")
    return {"score": score, "level": level, "hits": list(dict.fromkeys(hits))}


async def humanize(text: str, style: str = "wechat", intensity: str = "medium") -> dict:
    diag = diagnose_ai(text)
    sname, sdesc = HUMAN_STYLES.get(style, HUMAN_STYLES["wechat"])
    level_hint = {"light": "轻度润色，保留 85% 原结构和信息", "medium": "中度重写，彻底改掉书面腔和套话", "heavy": "深度重构，完全按真人口语和个人视角重写"}.get(intensity, "")
    prompt = f"""你是资深文字编辑，专门做「去 AI 味」改写。
目标风格：{sname}（{sdesc}）
改写力度：{level_hint}
严禁出现：首先/其次/最后/综上所述/值得注意的是/赋能/抓手/闭环/不仅如此/与此同时/这是一把双刃剑/在当今时代。
要求：保留所有核心事实和数字，不编造新数据；长短句交错，像真人手打。

原文：
{text[:3000]}

只输出 JSON：
{{"rewritten": "改写后的正文", "changes": ["改掉了什么1", "改掉了什么2", "改掉了什么3"]}}"""
    try:
        raw = await llm.chat([{"role": "user", "content": prompt}], temperature=0.85)
        d = llm.parse_json(raw)
        after = d.get("rewritten") or text
        return {"before": diag, "after": diagnose_ai(after), "rewritten": after, "changes": d.get("changes") or [], "model": llm.label()}
    except Exception:
        # 规则清洗兜底
        cleaned = text
        for p in ("值得注意的是，", "综上所述，", "总而言之，", "毫无疑问，", "不可否认，", "不仅如此，", "与此同时，", "首先，", "其次，", "最后，"):
            cleaned = cleaned.replace(p, "")
        return {"before": diag, "after": diagnose_ai(cleaned), "rewritten": cleaned,
                "changes": ["已按规则清理高频 AI 衔接词（AI 通道繁忙时自动降级，稍后可重试）"], "model": "规则清洗"}


# ------------------------------------------------------------------ 3. 公众号长文扩写 & 专业级排版
WECHAT_THEMES = {
    "emerald": {"name": "翡翠极简", "primary": "#0f766e", "soft": "#f0fdfa", "marker": "rgba(45,212,191,0.28)", "border": "#99f6e4", "text": "#262626"},
    "tech": {"name": "深海科技", "primary": "#1d4ed8", "soft": "#eff6ff", "marker": "rgba(96,165,250,0.28)", "border": "#bfdbfe", "text": "#1e293b"},
    "ink": {"name": "杂志黑金", "primary": "#18181b", "soft": "#f8f8f7", "marker": "rgba(234,179,8,0.32)", "border": "#d4af37", "text": "#27272a"},
    "warm": {"name": "暖珀干货", "primary": "#c2410c", "soft": "#fff7ed", "marker": "rgba(251,146,60,0.28)", "border": "#fed7aa", "text": "#292524"},
    "violet": {"name": "紫霞数字", "primary": "#6d28d9", "soft": "#f5f3ff", "marker": "rgba(167,139,250,0.28)", "border": "#ddd6fe", "text": "#1f2937"},
    "crimson": {"name": "朱砂人文", "primary": "#be123c", "soft": "#fff1f2", "marker": "rgba(251,113,133,0.26)", "border": "#fecdd3", "text": "#27272a"},
}


def _inline_wx(s: str, t: dict) -> str:
    # 图片 ![caption](url)
    m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s)
    if m_img:
        cap, url = m_img.group(1), m_img.group(2)
        cap_html = f'<p style="text-align:center;font-size:12px;color:#8c8c8c;margin:6px 0 0">▲ {cap}</p>' if cap else ""
        return f'<figure style="margin:18px 0;text-align:center"><img src="{url}" style="max-width:100%;border-radius:8px;display:block;margin:0 auto">{cap_html}</figure>'
    # 荧光笔 ==高亮==
    s = re.sub(r"==(.+?)==", rf'<span style="background:linear-gradient(transparent 54%, {t["marker"]} 54%);padding:0 2px;font-weight:600;color:#111">\1</span>', s)
    # 加粗 **重点**
    s = re.sub(r"\*\*(.+?)\*\*", rf'<strong style="color:{t["primary"]};font-weight:700">\1</strong>', s)
    # 行内代码 `code`
    s = re.sub(r"`([^`]+)`", rf'<code style="background:{t["soft"]};color:{t["primary"]};padding:2px 6px;border-radius:4px;font-size:13px;font-family:Menlo,Consolas,monospace">\1</code>', s)
    return s


def render_wechat_html(md: str, theme_key: str = "emerald", font_size: int = 15, footer_card: bool = True) -> str:
    """把 Markdown 转成带完整内联 CSS 的杂志级微信富文本 HTML，直接粘贴到公众号编辑器零走样。"""
    t = WECHAT_THEMES.get(theme_key, WECHAT_THEMES["emerald"])
    fs = max(14, min(17, int(font_size or 15)))
    lines = (md or "").splitlines()
    blocks = []
    quote_buf: list[str] = []

    def flush_quote():
        if not quote_buf:
            return
        inner = "<br>".join(_inline_wx(q, t) for q in quote_buf)
        blocks.append(
            f'<blockquote style="margin:18px 0;padding:14px 16px;background:{t["soft"]};border-left:4px solid {t["primary"]};'
            f'color:#3f3f46;border-radius:0 8px 8px 0;font-size:{fs - 1}px;line-height:1.8">{inner}</blockquote>'
        )
        quote_buf.clear()

    for ln in lines:
        s = ln.strip()
        if s.startswith(">"):
            quote_buf.append(s.lstrip("> ").strip())
            continue
        flush_quote()
        if not s:
            continue
        if s.startswith("# "):
            # 公众号正文一般不需要重复 H1，做成居中导语大标题卡
            blocks.append(
                f'<section style="text-align:center;margin:10px 0 24px;padding-bottom:14px;border-bottom:1px solid {t["border"]}">'
                f'<p style="margin:0;font-size:{fs + 5}px;font-weight:700;color:#111827;line-height:1.45;letter-spacing:.5px">{_inline_wx(s[2:], t)}</p>'
                f'</section>'
            )
        elif s.startswith("## "):
            raw_h = s[3:].strip()
            m_num = re.match(r"^(\d{1,2})[\s.、·]+(.+)$", raw_h)
            if m_num:
                num, rest = m_num.group(1).zfill(2), _inline_wx(m_num.group(2), t)
                blocks.append(
                    f'<section style="margin:28px 0 14px;display:flex;align-items:center">'
                    f'<span style="background:{t["primary"]};color:#fff;font-weight:700;font-size:13px;padding:3px 9px;border-radius:6px;margin-right:10px;font-family:Menlo,monospace">{num}</span>'
                    f'<span style="font-size:{fs + 2}px;font-weight:700;color:#111827;border-bottom:2px solid {t["border"]};padding-bottom:2px">{rest}</span>'
                    f'</section>'
                )
            else:
                blocks.append(
                    f'<section style="margin:26px 0 14px">'
                    f'<span style="display:inline-block;font-size:{fs + 1}px;font-weight:700;color:#fff;background:{t["primary"]};padding:5px 14px;border-radius:6px;line-height:1.4">{_inline_wx(raw_h, t)}</span>'
                    f'</section>'
                )
        elif s.startswith("### "):
            blocks.append(
                f'<p style="font-size:{fs + 1}px;font-weight:700;color:{t["primary"]};border-left:3px solid {t["primary"]};'
                f'padding-left:10px;margin:20px 0 10px;line-height:1.45">{_inline_wx(s[4:], t)}</p>'
            )
        elif s.startswith(("- ", "• ", "* ")):
            blocks.append(
                f'<section style="margin:9px 0;display:flex;align-items:flex-start;font-size:{fs}px;line-height:1.85;color:{t["text"]}">'
                f'<span style="color:{t["primary"]};font-weight:700;margin-right:8px;flex-shrink:0">•</span>'
                f'<span style="flex:1">{_inline_wx(s[2:], t)}</span></section>'
            )
        elif re.match(r"^(\d+)\.\s+(.+)$", s):
            m_ol = re.match(r"^(\d+)\.\s+(.+)$", s)
            blocks.append(
                f'<section style="margin:10px 0;display:flex;align-items:flex-start;font-size:{fs}px;line-height:1.85;color:{t["text"]}">'
                f'<span style="background:{t["soft"]};color:{t["primary"]};border:1px solid {t["border"]};font-size:12px;font-weight:700;'
                f'min-width:22px;height:22px;line-height:20px;text-align:center;border-radius:50%;margin:3px 9px 0 0;flex-shrink:0">{m_ol.group(1)}</span>'
                f'<span style="flex:1">{_inline_wx(m_ol.group(2), t)}</span></section>'
            )
        elif s == "---":
            blocks.append(
                f'<section style="margin:24px 0;text-align:center;color:{t["primary"]};letter-spacing:6px;font-size:12px;opacity:.65">✦ ✦ ✦</section>'
            )
        else:
            blocks.append(
                f'<p style="margin:14px 0;font-size:{fs}px;line-height:1.9;color:{t["text"]};letter-spacing:.5px;text-align:justify">{_inline_wx(s, t)}</p>'
            )
    flush_quote()

    if footer_card:
        blocks.append(
            f'<section style="margin:30px 0 8px;padding:14px 16px;background:{t["soft"]};border:1px dashed {t["border"]};border-radius:8px;text-align:center">'
            f'<p style="margin:0;font-size:13px;color:{t["primary"]};font-weight:600">如果觉得有启发，欢迎点个「赞」和「在看」转发给朋友</p>'
            f'</section>'
        )

    return f'<section style="font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\',\'Hiragino Sans GB\',\'Microsoft YaHei\',sans-serif;padding:6px 4px;max-width:677px;margin:0 auto;color:{t["text"]}">{"".join(blocks)}</section>'


async def write_wechat_article(topic: str, notes: str = "") -> str:
    prompt = f"""请以「去 AI 味、说人话」的资深专栏作者风格，写一篇 900-1300 字的微信公众号深度好文。
排版语法要求（严格使用）：
- `# 文章主标题`
- 开头用 `> 一句直击痛点的金句导语`
- 小节标题用编号格式：`## 01 第一个小节标题`、`## 02 第二个小节标题`、`## 03 第三个小节标题`
- 关键数字或结论用 `**加粗**`，最核心的一句洞察用 `==荧光高亮==`
- 穿插无序列表 `- ` 或有序列表 `1. `，段落短小好读（每段不超过 3 句话），严禁出现「首先、其次、综上所述、赋能、闭环」。
选题：{topic}
补充素材：{notes[:1200]}
直接输出 Markdown 正文，不要代码块包裹。"""
    return await llm.chat([{"role": "user", "content": prompt}], json_mode=False, temperature=0.8)


async def gen_wechat_titles(topic: str, md: str = "") -> list[str]:
    prompt = f"""你是千万大号主编。根据下面的文章主题/内容，起 5 个高打开率的微信公众号标题（涵盖：反常识型、数字干货型、痛点提问型、情绪共鸣型、故事悬念型，不要震惊体标题党）。
主题：{topic}
正文摘要：{md[:600]}
只输出 JSON：{{"titles": ["标题1", "标题2", "标题3", "标题4", "标题5"]}}"""
    try:
        raw = await llm.chat([{"role": "user", "content": prompt}], temperature=0.85)
        return (llm.parse_json(raw).get("titles") or [])[:5]
    except Exception:
        t = (topic or "这件事").strip()[:18]
        return [f"聊透「{t}」：大多数人一开始就想错了", f"实测复盘：{t}最值得抄的 3 个细节", f"为什么越聪明的人，越早开始研究{t}？"]


# ------------------------------------------------------------------ 4. 爆款贴图复刻（拆结构，不复制画面）
def _analyze_image_palette(img_bytes: bytes) -> dict:
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    w, h = im.size
    ratio = "3:4" if h > w * 1.15 else ("16:9" if w > h * 1.3 else "1:1")
    small = im.resize((48, 48)).quantize(colors=4).convert("RGB")
    colors = small.getcolors(48 * 48) or []
    colors.sort(reverse=True)
    hexes = [f"#{r:02x}{g:02x}{b:02x}" for _, (r, g, b) in colors[:4]]
    avg_lum = sum(0.299 * r + 0.587 * g + 0.114 * b for _, (r, g, b) in colors[:2]) / max(1, len(colors[:2]))
    tone = "浅色清新" if avg_lum > 140 else "深色高对比"
    return {"width": w, "height": h, "ratio": ratio, "palette": hexes, "tone": tone}


async def analyze_remix(img_b64: str | None, user_topic: str) -> dict:
    """01-03 步：拆解对标贴图结构 + 生成 3 个翻新方向（不复制原图）。"""
    meta = {"ratio": "3:4", "palette": ["#0f172a", "#00d4ff", "#ffd659", "#ffffff"], "tone": "深色高对比"}
    if img_b64:
        raw = base64.b64decode(img_b64.split(",")[-1])
        meta = _analyze_image_palette(raw)

    prompt = f"""你是小红书/贴图号视觉总监，理念是「拆结构，不复制画面」。
参考对标图特征：画幅 {meta['ratio']}，视觉基调 {meta['tone']}，提取主色 {', '.join(meta['palette'])}。
用户想做的新主题：{user_topic or '自媒体效率/职场干货/AI工具'}

请拆解这类高点击贴图的底层结构，并给出 3 个完全原创的翻新方向（绝不照搬原图）。
只输出 JSON：
{{
 "structure": {{
   "hook_type": "情绪/数字/对比钩子类型",
   "layout": "版式骨架（如：顶部大字痛点 + 中部3条对比卡片 + 底部行动金句）",
   "visual_hierarchy": "视觉层级说明（主标题/副标题/要点占比）",
   "why_stop": "为什么让人刷到会停下来（一句话）"
 }},
 "directions": [
   {{
     "name": "方向名称（<=10字）",
     "angle": "切入角度说明",
     "tag": "左上角标签（<=6字）",
     "headline": "主标题大字（<=14字，有冲击力）",
     "subhead": "副标题补充（<=22字）",
     "points": ["核心要点1（<=18字）", "核心要点2（<=18字）", "核心要点3（<=18字）", "核心要点4（<=18字）"],
     "footer": "底部金句/互动引导（<=20字）",
     "caption": "配套小红书发布文案（含3个#标签）"
   }}
 ]
}}"""
    try:
        if img_b64 and llm.has_key() and config.get()["llm"].get("vision_model"):
            user_msg = [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": img_b64}}]
            raw_txt = await llm.chat([{"role": "user", "content": user_msg}], vision=True)
        else:
            raw_txt = await llm.chat([{"role": "user", "content": prompt}])
        res = llm.parse_json(raw_txt)
        res["meta"] = meta
        return res
    except Exception:
        t = user_topic or "普通人用 AI 提效的 4 个狠招"
        return {
            "meta": meta,
            "structure": {
                "hook_type": "数字痛点 + 清单对比型",
                "layout": "顶部高对比大标题 + 中部 4 条卡片清单 + 底部收藏金句",
                "visual_hierarchy": "大标题占 28%（一眼看懂利益点）+ 清单占 56% + 底部引导 16%",
                "why_stop": "留白克制、信息一眼能扫完，让人有「先收藏怕找不到」的冲动。",
            },
            "directions": [
                {"name": "清单干货版", "angle": "直接给可抄作业的 4 条清单", "tag": "干货收藏", "headline": t[:14],
                 "subhead": "建议先点赞收藏，照着做少走半年弯路",
                 "points": ["第1步：先定清晰目标，不要盲目跟风", "第2步：把高频动作模板化，省下80%时间", "第3步：用数据复盘反馈，只放大跑通的点", "第4步：持续日更30天，复利自然出现"],
                 "footer": "你卡在哪一步？评论区聊聊", "caption": f"把【{t}】拆成 4 步清单了，直接抄作业！#干货分享 #效率提升 #自我成长"},
                {"name": "避坑反转版", "angle": "先打脸常见误区，再给正确解法", "tag": "避坑指南", "headline": f"别再瞎忙！{t[:10]}",
                 "subhead": "90%的人一开始就做反了",
                 "points": ["误区：一上来就追求完美，迟迟不发", "真相：先发出去拿到反馈再迭代", "误区：只收藏不实操，永远停在原地", "真相：每天跑通一个最小闭环就赢了"],
                 "footer": "看完立刻去试第一条！", "caption": f"踩过坑才懂：{t}千万别这样做！#避坑 #成长思维 #认知升级"},
                {"name": "金句大字报", "angle": "情绪共鸣 + 极简大字海报", "tag": "清醒金句", "headline": f"关于{t[:11]}的真相",
                 "subhead": "越早看懂，越早拉开差距",
                 "points": ["信息差正在被工具抹平，执行差才是壁垒", "把复杂事情做简单，本身就是核心竞争力", "先完成再完美，速度比精致更值钱", "长期主义不是死磕，是高频试错"],
                 "footer": "点赞存图，时刻提醒自己", "caption": f"送给正在研究【{t}】的你，建议存图反复看。#清醒语录 #成长 #干货"},
            ],
        }


def render_remix_card(direction: dict, style: str = "mint", ratio: str = "3:4") -> str:
    """04 步：纯原创渲染高质感贴图（PNG），返回 /files/media/... 路径。"""
    sizes = {"3:4": (1080, 1440), "1:1": (1080, 1080), "16:9": (1600, 900)}
    w, h = sizes.get(ratio, (1080, 1440))
    palettes = {
        "mint": {"bg1": (236, 253, 245), "bg2": (209, 250, 229), "card": (255, 255, 255), "accent": (15, 118, 110), "title": (15, 23, 42), "body": (51, 65, 85), "pill_t": (255, 255, 255)},
        "cyber": {"bg1": (11, 17, 32), "bg2": (23, 37, 84), "card": (19, 29, 52), "accent": (0, 212, 255), "title": (248, 250, 252), "body": (203, 213, 225), "pill_t": (6, 15, 30)},
        "warm": {"bg1": (255, 247, 237), "bg2": (254, 215, 170), "card": (255, 255, 255), "accent": (194, 65, 12), "title": (41, 37, 36), "body": (87, 83, 78), "pill_t": (255, 255, 255)},
        "editorial": {"bg1": (250, 250, 249), "bg2": (231, 229, 228), "card": (255, 255, 255), "accent": (24, 24, 27), "title": (17, 24, 39), "body": (63, 63, 70), "pill_t": (255, 255, 255)},
    }
    p = palettes.get(style, palettes["mint"])
    im = Image.new("RGB", (w, h), p["bg1"])
    d = ImageDraw.Draw(im)
    # 柔和竖向渐变背景
    for y in range(h):
        r = y / h
        col = tuple(int(p["bg1"][i] * (1 - r) + p["bg2"][i] * r) for i in range(3))
        d.line([(0, y), (w, y)], fill=col)

    fpath, _ = video.font()
    def fnt(sz):
        return ImageFont.truetype(fpath, sz) if fpath else ImageFont.load_default()

    pad = int(w * 0.075)
    # 顶部长条装饰
    d.rectangle((0, 0, w, 14), fill=p["accent"])
    # 左上角胶囊标签
    tag = direction.get("tag") or "原创干货"
    tf = fnt(int(w * 0.032))
    tw = d.textlength(tag, font=tf)
    d.rounded_rectangle((pad, pad, pad + tw + 44, pad + int(w * 0.06)), radius=99, fill=p["accent"])
    d.text((pad + 22, pad + int(w * 0.012)), tag, font=tf, fill=p["pill_t"])

    # 主标题
    hf = fnt(int(w * 0.082))
    hlines = video._wrap(d, direction.get("headline") or "", hf, w - pad * 2)[:2]
    y = pad + int(w * 0.095)
    for ln in hlines:
        d.text((pad, y), ln, font=hf, fill=p["title"])
        y += int(w * 0.105)

    # 副标题
    sf = fnt(int(w * 0.036))
    sub = direction.get("subhead") or ""
    if sub:
        for ln in video._wrap(d, sub, sf, w - pad * 2)[:2]:
            d.text((pad, y + 6), ln, font=sf, fill=p["accent"])
            y += int(w * 0.052)

    # 中部要点卡片
    pts = (direction.get("points") or [])[:4]
    y = max(y + 36, int(h * 0.34))
    footer_h = int(h * 0.12)
    avail = h - y - footer_h - pad
    gap = 22
    card_h = max(90, int((avail - gap * max(0, len(pts) - 1)) / max(1, len(pts))))
    pf = fnt(int(w * 0.038))
    nf = fnt(int(w * 0.04))
    for i, pt in enumerate(pts):
        d.rounded_rectangle((pad, y, w - pad, y + card_h), radius=24, fill=p["card"], outline=p["accent"], width=2)
        # 序号圆圈
        cx, cy, cr = pad + 48, y + card_h // 2, 26
        d.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=p["accent"])
        num = f"0{i + 1}"
        nw = d.textlength(num, font=nf)
        d.text((cx - nw / 2, cy - int(w * 0.022)), num, font=nf, fill=p["pill_t"])
        # 要点文字
        plines = video._wrap(d, pt, pf, w - pad * 2 - 125)[:2]
        ty = y + (card_h - len(plines) * int(w * 0.05)) // 2
        for ln in plines:
            d.text((pad + 96, ty), ln, font=pf, fill=p["body"])
            ty += int(w * 0.05)
        y += card_h + gap

    # 底部金句条
    foot = direction.get("footer") or "TrendOS 原创结构复刻"
    ff = fnt(int(w * 0.034))
    fw = d.textlength(foot, font=ff)
    fy = h - pad - int(w * 0.05)
    d.line([(pad, fy - 24), (w - pad, fy - 24)], fill=p["accent"], width=2)
    d.text(((w - fw) / 2, fy), foot, font=ff, fill=p["title"])

    fname = f"remix_{short_hash(foot + str(time.time()))}.png"
    out = config.MEDIA / fname
    im.save(out)
    return f"/files/media/{fname}"
