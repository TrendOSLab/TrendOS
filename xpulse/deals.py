"""羊毛空间：全栈聚合免费 / 限免 / 低价羊毛与 AI 网关情报。

严格遵守以下规格：
- 仅用公开搜索、无需登录的 4 个来源：LINUX DO、V2EX、NodeSeek、X（不接 AppInn，不造假数据）
- 每小时自动刷新一次
- 保留规则：普通羊毛帖 7 天，教程类帖 30 天；全库硬上限 200 条（清过期 -> 重打分 -> 裁综合排名最低者）
- 综合排名 = 内容质量分 + 新鲜度分(12 -> 0 线性衰减) - (估算时间 1) - (已读 8)
- 严格去重 (source, ext_id)；过滤求购帖、纯求推荐/求助帖，保留 how-to/攻略类
- 重点词：gpt / claude / muse / gemini / vps / 家宽ip（+6 分并绕过阈值，专门搜索，7 天计数）
- AI 网关标签：Magpie(严格网关语境，排除 Emby/喜鹊/影视/媒体库) / CC Switch / Claude Code Router / CLIProxyAPI / OmniRoute / 9router
- 真实时间硬约束：绝不用抓取时间充当发布时间；X 用 Snowflake ID 推导；LINUX DO 缺日期按主题 ID 插值标「约」且不进今日精选；每轮最多 6 条标题搜索核验滞后 (>24h 触发滞后提示)
"""
from __future__ import annotations

import asyncio
import json
import re
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote

from . import config, db, llm
from .sources.x_source import TWEET_URL_RE, fetch_tweet
from .util import client, parse_time, strip_html

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _deal_proxy() -> str | None:
    return config.active_proxy()


def _deal_client(timeout: int = 14, headers: dict | None = None):
    kw: dict = {"timeout": timeout}
    if headers:
        kw["headers"] = headers
    p = _deal_proxy()
    if p:
        kw["proxy"] = p
    return client(**kw)

MAX_ITEMS = 200
REFRESH_INTERVAL_S = 3600
WIN_NORMAL = 7 * 86400
WIN_TUTORIAL = 30 * 86400
TWITTER_EPOCH_MS = 1288834974657

# ---------------- 词表与规则 ----------------
FOCUS_WORDS: list[tuple[str, list[str]]] = [
    ("gpt", ["gpt", "chatgpt", "openai", "o1", "o3", "o4", "codex"]),
    ("claude", ["claude", "anthropic", "claude code", "sonnet", "opus"]),
    ("muse", ["muse", "museai", "muse spark"]),
    ("gemini", ["gemini", "aistudio", "ai studio", "google ai"]),
    ("vps", ["vps", "云服务器", "小鸡", "nat鸡", "甲骨文", "oracle cloud", "racknerd", "dmit", "搬瓦工", "clawcloud", "servarica", "绿云"]),
    ("家宽ip", ["家宽ip", "家宽", "住宅ip", "住宅 ip", "双isp", "isp ip", "原生ip", "静态住宅", "家宽节点"]),
]

AI_GW_TOOLS = ["cc switch", "cc-switch", "claude code router", "claudecoderouter", "cliproxyapi", "omniroute", "9router"]
MAGPIE_GW_CTX = ["网关", "路由", "router", "gateway", "claude code", "codex", "agent", "yetone", "模型切换", "订阅切换", "api", "llm", "代理", "中转", "switch", "claude", "openai"]
MAGPIE_EXCL_CTX = ["emby", "喜鹊", "影视", "媒体库", "plex", "jellyfin", "片源", "剧集", "番剧", "nas影视"]

TUTORIAL_RE = re.compile(
    r"(如何|怎么|教你怎么|手把手|保姆级).{0,8}(注册|配置|搭建|申请|白嫖|领取|安装|部署|使用|开通|过审)|"
    r"(教程|攻略|指南|手把手|保姆级|实操|配置方法|搭建记录|注册流程|申请步骤)",
    re.I,
)

# 求购帖严格过滤：以"收"开头(含[收]/【收】)、含"回收"、求购/收购、价格+"收"
WTB_START_RE = re.compile(r"^\s*(?:[\[【\(（]\s*)?收(?:\s*[\]】\)）]|[^藏益获费效])")
WTB_BODY_RE = re.compile(r"(回收|求购|收购|高价收|诚心收|明盘收|溢价收|\d+(?:\.\d+)?\s*(?:元|块|r|rmb|刀|u|usd|cny|¥|\$)\s*收|收个|收一台|收一个|收只)", re.I)

# 纯求推荐/求助过滤（同时保护 how-to / 攻略 / 含怎么/如何/疑问/用啥）
PURE_HELP_RE = re.compile(r"(求推荐|求助|求一个|求个|有没有推荐|大家推荐|求问|帮推荐|求大佬推荐|请问有推荐)", re.I)
KEEP_HOWTO_RE = re.compile(r"(怎么|如何|疑问|用啥|教程|攻略|指南|分享|白嫖|免费|限免|优惠|低价|折扣|福利|开源|抽奖)", re.I)

COST_BONUS_WORDS = ["低成本", "零成本", "省钱"]
FREE_RE = re.compile(r"(免费|白嫖|0元|零元|免费领|免费送|公益|送额度|免费用|free|0成本|零成本|羊毛|薅)", re.I)
LIMIT_FREE_RE = re.compile(r"(限免|限时免费|限时福利|限时领|限时免费领|限时白嫖|内测免费|公测免费)", re.I)
LOW_PRICE_RE = re.compile(r"(低价|特价|骨折|史低|优惠|折扣|便宜|性价比|低成本|省钱|年付|月付|代金券|优惠码|promo|黑五|活动价|\d+折|\d+元/年|\d+刀/年)", re.I)

SOURCE_MIN_QUALITY = {"v2ex": 2.0, "nodeseek": 2.0, "linuxdo": 0.0, "x": 0.0}

_refresh_lock = asyncio.Lock()


def snowflake_ts(tid: str) -> float | None:
    try:
        n = int(tid)
        if n < (1 << 22):
            return None
        ts = ((n >> 22) + TWITTER_EPOCH_MS) / 1000.0
        # 合理性校验：2010 年至今 + 1 小时内
        if 1288834974 <= ts <= time.time() + 3600:
            return ts
    except Exception:
        pass
    return None


def is_wtb(title: str) -> bool:
    """求购帖过滤：以收开头(含[收])、含回收、求购/收购、价格+收。"""
    t = (title or "").strip()
    if WTB_START_RE.search(t):
        return True
    if WTB_BODY_RE.search(t):
        return True
    return False


def is_pure_help(title: str) -> bool:
    """只删除纯求推荐/求助帖，保留 how-to/攻略类（含怎么/如何/疑问/用啥形式）。"""
    t = (title or "").strip()
    if not PURE_HELP_RE.search(t):
        return False
    if KEEP_HOWTO_RE.search(t):
        return False
    return True


def detect_ai_gateway(text: str) -> bool:
    low = (text or "").lower()
    if any(k in low for k in AI_GW_TOOLS):
        return True
    if "magpie" in low:
        if any(ex in low for ex in MAGPIE_EXCL_CTX):
            return False
        if any(ctx in low for ctx in MAGPIE_GW_CTX):
            return True
    return False


def detect_focus_tags(text: str) -> list[str]:
    low = (text or "").lower()
    hits = []
    for tag, kws in FOCUS_WORDS:
        if any(k in low for k in kws):
            hits.append(tag)
    return hits


def detect_deal_types(text: str) -> list[str]:
    types = []
    if LIMIT_FREE_RE.search(text):
        types.append("限免")
    if FREE_RE.search(text):
        types.append("免费")
    if LOW_PRICE_RE.search(text):
        types.append("低价")
    return types


def evaluate(item: dict, now: float | None = None) -> dict:
    """用当前词表计算内容质量分、新鲜度分、综合排名、标签与是否教程。"""
    now = now or time.time()
    title = item.get("title") or ""
    summary = item.get("summary") or ""
    blob = f"{title} {summary}"
    is_tut = 1 if TUTORIAL_RE.search(blob) else 0
    focus = detect_focus_tags(blob)
    ai_gw = 1 if detect_ai_gateway(blob) else 0
    dtypes = detect_deal_types(blob)

    # 内容质量分
    q = 0.0
    if "限免" in dtypes:
        q += 3.0
    if "免费" in dtypes:
        q += 2.5
    if "低价" in dtypes:
        q += 2.0
    if is_tut:
        q += 2.5
    if focus:
        q += 6.0  # 命中重点词加 6 分并可绕过最低阈值
    if ai_gw:
        q += 6.0  # AI 网关工具加权
    # “低成本、零成本、省钱”每个加 2 分
    for kw in COST_BONUS_WORDS:
        if kw in blob:
            q += 2.0
    # 含具体数字优惠/额度/金额小幅加分
    if re.search(r"(\$\d+|\d+刀|\d+元|\d+折|\d+g|\d+t|\d+m|api|额度|优惠码|invite|邀请码)", blob, re.I):
        q += 1.0

    # 新鲜度分：发布时 +12，各自保留窗口内线性衰减到 0
    win = WIN_TUTORIAL if is_tut else WIN_NORMAL
    age = max(0.0, now - float(item["published_at"]))
    fresh = max(0.0, 12.0 * (1.0 - age / win))
    est_pen = 1.0 if item.get("time_estimated") else 0.0
    read_pen = 8.0 if item.get("is_read") else 0.0
    rank = round(q + fresh - est_pen - read_pen, 1)

    item["is_tutorial"] = is_tut
    item["deal_types"] = dtypes
    item["focus_tags"] = focus
    item["ai_gateway"] = ai_gw
    item["quality_score"] = round(q, 1)
    item["fresh_score"] = round(fresh, 1)
    item["rank_score"] = rank
    return item


def passes_threshold(item: dict) -> bool:
    if item["focus_tags"] or item["ai_gateway"]:
        return True  # 命中重点词或 AI 网关绕过最低阈值
    min_q = SOURCE_MIN_QUALITY.get(item["source"], 0.0)
    return item["quality_score"] >= min_q


# ---------------- 4 个公开免登录数据源 ----------------
async def _fetch_v2ex() -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    now = time.time()

    def add_topic(t: dict):
        tid = str(t.get("id") or "")
        created = t.get("created")
        if not tid or tid in seen or not created:
            return
        seen.add(tid)
        title = (t.get("title") or "").strip()
        if not title:
            return
        out.append({
            "id": f"v2ex:{tid}", "source": "v2ex", "ext_id": tid,
            "title": title, "url": t.get("url") or f"https://www.v2ex.com/t/{tid}",
            "author": (t.get("member") or {}).get("username") or t.get("member") or "",
            "summary": strip_html(t.get("content") or "")[:300],
            "published_at": float(created), "time_estimated": 0, "fetched_at": now,
        })

    async with _deal_client(timeout=14) as c:
        # 1) 公开节点与最新主题（deals / free / share / latest）
        urls = [
            "https://www.v2ex.com/api/topics/show.json?node_name=deals",
            "https://www.v2ex.com/api/topics/show.json?node_name=free",
            "https://www.v2ex.com/api/topics/show.json?node_name=share",
            "https://www.v2ex.com/api/topics/latest.json",
        ]
        resps = await asyncio.gather(*(c.get(u) for u in urls), return_exceptions=True)
        for r in resps:
            if isinstance(r, Exception) or r.status_code != 200:
                continue
            try:
                data = r.json()
                if isinstance(data, list):
                    for t in data:
                        add_topic(t)
            except Exception:
                pass
        # 2) sov2ex 公开搜索：对重点词 & AI 网关做专门检索
        queries = ["gpt", "claude", "gemini", "vps", "家宽", "住宅IP", "muse", "Claude Code Router", "CC Switch", "CLIProxyAPI", "OmniRoute", "9router", "Magpie 网关", "免费 限免"]
        gte = int(now - WIN_TUTORIAL)
        sem = asyncio.Semaphore(4)

        async def search_sov2ex(q: str):
            async with sem:
                try:
                    r = await c.get("https://www.sov2ex.com/api/search",
                                    params={"q": q, "size": 15, "sort": "created", "gte": gte}, timeout=10)
                    if r.status_code != 200:
                        return
                    for h in (r.json().get("hits") or []):
                        s = h.get("_source") or {}
                        if s.get("id") and s.get("created"):
                            add_topic({"id": s["id"], "title": s.get("title", ""), "member": s.get("member", ""),
                                       "content": s.get("content", ""), "created": s["created"]})
                except Exception:
                    pass

        await asyncio.gather(*(search_sov2ex(q) for q in queries))
    if not out:
        try:
            from . import opencli_bridge
            out.extend(await opencli_bridge.fetch_v2ex_deals())
        except Exception:
            pass
    return out


async def _fetch_nodeseek() -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    now = time.time()
    async with _deal_client(timeout=14) as c:
        # 1) NodeSeek 公开 RSS（含真实 pubDate）
        try:
            r = await c.get("https://rss.nodeseek.com/")
            if r.status_code == 200:
                root = ET.fromstring(r.content)
                for item in root.findall(".//item"):
                    title = strip_html((item.findtext("title") or "").strip())
                    link = (item.findtext("link") or "").strip()
                    pub_raw = (item.findtext("pubDate") or "").strip()
                    if not title or not link or not pub_raw:
                        continue
                    m = re.search(r"post-(\d+)", link)
                    ext_id = m.group(1) if m else link.rstrip("/").split("/")[-1]
                    if ext_id in seen:
                        continue
                    seen.add(ext_id)
                    ts = parse_time(pub_raw)
                    # 验证不是 parse_time 兜底的当前时间
                    if abs(ts - now) < 2 and str(time.gmtime().tm_year) not in pub_raw:
                        continue
                    out.append({
                        "id": f"nodeseek:{ext_id}", "source": "nodeseek", "ext_id": ext_id,
                        "title": title, "url": link,
                        "author": strip_html(item.findtext("{http://purl.org/dc/elements/1.1/}creator") or item.findtext("author") or ""),
                        "summary": strip_html(item.findtext("description") or "")[:300],
                        "published_at": ts, "time_estimated": 0, "fetched_at": now,
                    })
        except Exception:
            pass
    return out


def _interpolate_linuxdo_ts(tid: int, anchors: list[tuple[int, float]]) -> float | None:
    """LINUX DO 无可解析日期的帖子：用同源已标日期帖子的主题 ID 线性插值估算（绝不用抓取时间）。"""
    if len(anchors) < 2:
        return None
    anchors = sorted(anchors, key=lambda x: x[0])
    # 找最邻近的两个锚点做插值/外推
    lo, hi = anchors[0], anchors[-1]
    for i in range(len(anchors) - 1):
        if anchors[i][0] <= tid <= anchors[i + 1][0]:
            lo, hi = anchors[i], anchors[i + 1]
            break
    else:
        if tid < anchors[0][0]:
            lo, hi = anchors[0], anchors[1]
        else:
            lo, hi = anchors[-2], anchors[-1]
    if hi[0] == lo[0]:
        return None
    slope = (hi[1] - lo[1]) / (hi[0] - lo[0])
    est = lo[1] + slope * (tid - lo[0])
    # 合理性保护：不晚于当前时间
    return min(est, time.time() - 60)


async def _fetch_linuxdo() -> list[dict]:
    raw_items: list[dict] = []
    seen: set[str] = set()
    now = time.time()
    anchors: list[tuple[int, float]] = []

    # 从 DB 已有带真实日期的 linuxdo 帖子补充插值锚点
    for r in db.q("SELECT ext_id, published_at FROM deals WHERE source='linuxdo' AND time_estimated=0"):
        if str(r["ext_id"]).isdigit():
            anchors.append((int(r["ext_id"]), float(r["published_at"])))

    def add_ld(tid: str, title: str, url: str, created_str: str | None, author: str = "", summary: str = ""):
        if not tid or tid in seen or not title:
            return
        seen.add(tid)
        ts = None
        if created_str:
            parsed = parse_time(created_str)
            if abs(parsed - now) > 2 or str(time.gmtime().tm_year) in created_str:
                ts = parsed
                if tid.isdigit():
                    anchors.append((int(tid), ts))
        raw_items.append({
            "id": f"linuxdo:{tid}", "source": "linuxdo", "ext_id": tid,
            "title": title, "url": url, "author": author, "summary": summary[:300],
            "published_at": ts, "time_estimated": 0 if ts is not None else 1, "fetched_at": now,
        })

    async with _deal_client(timeout=14, headers={"Accept": "application/json"}) as c:
        # 1) 公开分类与最新列表（福利羊毛 / 开发调优 / 资源荟萃）
        endpoints = [
            "https://linux.do/c/welfare/36.json",
            "https://linux.do/latest.json",
            "https://linux.do/top.json?period=weekly",
        ]
        # 2) 公开搜索重点词与 AI 网关
        for q in ("gpt", "claude", "gemini", "vps", "家宽", "muse", "CC Switch", "CLIProxyAPI", "OmniRoute", "9router", "Magpie", "免费 限免"):
            endpoints.append(f"https://linux.do/search.json?q={quote(q + ' order:latest')}")
        sem = asyncio.Semaphore(4)

        async def grab(u: str):
            async with sem:
                try:
                    r = await c.get(u, timeout=12)
                    if r.status_code != 200 or "json" not in (r.headers.get("content-type") or ""):
                        return
                    j = r.json()
                    topics = (j.get("topic_list") or {}).get("topics") or j.get("topics") or []
                    for t in topics:
                        tid = str(t.get("id") or "")
                        slug = t.get("slug") or "topic"
                        add_ld(tid, (t.get("title") or "").strip(), f"https://linux.do/t/{slug}/{tid}",
                               t.get("created_at"), summary=t.get("excerpt") or "")
                except Exception:
                    pass

        await asyncio.gather(*(grab(u) for u in endpoints))

        # 3) 公开 RSS 兜底（同样无需登录，含真实 pubDate）
        try:
            r = await c.get("https://linux.do/latest.rss", timeout=12)
            if r.status_code == 200 and b"<item>" in r.content:
                root = ET.fromstring(r.content)
                for item in root.findall(".//item"):
                    link = (item.findtext("link") or "").strip()
                    m = re.search(r"/t/(?:[^/]+/)?(\d+)", link)
                    if not m:
                        continue
                    add_ld(m.group(1), strip_html(item.findtext("title") or ""), link,
                           (item.findtext("pubDate") or "").strip(),
                           author=strip_html(item.findtext("{http://purl.org/dc/elements/1.1/}creator") or ""),
                           summary=strip_html(item.findtext("description") or ""))
        except Exception:
            pass

    # 对缺失日期的 LINUX DO 帖子按主题 ID 线性插值估算；无锚点则舍弃（绝不用抓取时间）
    out: list[dict] = []
    for it in raw_items:
        if it["published_at"] is None:
            if it["ext_id"].isdigit():
                est = _interpolate_linuxdo_ts(int(it["ext_id"]), anchors)
                if est is not None:
                    it["published_at"] = est
                    it["time_estimated"] = 1
                    out.append(it)
        else:
            out.append(it)
    return out


async def _fetch_x_deals() -> list[dict]:
    """X 来源：免登录公开搜索发现真实 <handle>/status/<id> 链接，用 Snowflake ID 推导真实发布时间。"""
    found: dict[str, str] = {}  # tid -> handle
    now = time.time()

    def collect(text: str):
        for handle, tid in TWEET_URL_RE.findall(text or ""):
            if handle.lower() not in ("i", "intent", "search", "home") and tid not in found:
                if snowflake_ts(tid) is not None:
                    found[tid] = handle

    async with _deal_client(timeout=14) as c:
        # 1) HN Algolia 专门检索重点词 + AI 网关相关的 x.com/status 链接
        qs = ["x.com", "gpt", "claude", "gemini", "vps", "Claude Code Router", "CLIProxyAPI", "CC Switch", "OmniRoute", "free"]
        for q in qs[:6]:
            try:
                r = await c.get("https://hn.algolia.com/api/v1/search_by_date",
                                params={"query": q, "restrictSearchableAttributes": "url" if q == "x.com" else "title,url",
                                        "tags": "story", "hitsPerPage": 35})
                if r.status_code == 200:
                    for h in r.json().get("hits") or []:
                        collect(h.get("url") or "")
                        collect(h.get("story_text") or "")
            except Exception:
                pass
        # 2) 从已有库中扫描可能携带 x.com/<handle>/status/<id> 的链接
        for r in db.q("SELECT url, content FROM items WHERE url LIKE '%x.com/%/status/%' OR content LIKE '%x.com/%/status/%' LIMIT 40"):
            collect(r.get("url") or "")
            collect(r.get("content") or "")

    out: list[dict] = []
    sem = asyncio.Semaphore(6)

    async def enrich(tid: str, handle: str):
        ts = snowflake_ts(tid)
        if ts is None or now - ts > WIN_TUTORIAL:
            return
        async with sem:
            try:
                tw = await fetch_tweet(f"https://x.com/{handle}/status/{tid}")
                real_handle = tw.get("author_handle") or handle
                out.append({
                    "id": f"x:{tid}", "source": "x", "ext_id": tid,
                    "title": (tw.get("title") or "")[:240],
                    "url": f"https://x.com/{real_handle}/status/{tid}",
                    "author": f"@{real_handle}",
                    "summary": (tw.get("content") or "")[:300],
                    "published_at": ts,  # 严格以 Snowflake 时间戳为准
                    "time_estimated": 0, "fetched_at": now,
                })
            except Exception:
                pass

    await asyncio.gather(*(enrich(tid, h) for tid, h in list(found.items())[:24]))
    return out


# ---------------- 标题搜索时间核验（每轮最多 6 条，超过 24h 触发滞后提示） ----------------
async def _verify_lag(candidates: list[dict]) -> dict:
    """每轮最多对 6 条帖子做公开标题搜索核验，比较原始发布时间是否滞后超过 24 小时。"""
    checked = 0
    lagged: list[dict] = []
    max_lag_h = 0.0
    async with client(timeout=10) as c:
        for it in candidates[:6]:
            q = re.sub(r"[\[【\(（].*?[\]】\)）]", "", it["title"]).strip()[:40]
            if len(q) < 4:
                continue
            checked += 1
            earlier_ts: float | None = None
            # 只接受标题高度相似的结果，避免误匹配无关老帖
            title_low = it["title"].lower()
            def _similar(cand: str) -> bool:
                c_low = (cand or "").lower()
                if not c_low:
                    return False
                zh1 = set(re.findall(r"[\u4e00-\u9fff]{2}", title_low))
                zh2 = set(re.findall(r"[\u4e00-\u9fff]{2}", c_low))
                if zh1 and zh2:
                    return len(zh1 & zh2) / max(1, min(len(zh1), len(zh2))) >= 0.45
                w1 = set(re.findall(r"[a-z0-9]{3,}", title_low))
                w2 = set(re.findall(r"[a-z0-9]{3,}", c_low))
                return bool(w1 and w2 and len(w1 & w2) / max(1, min(len(w1), len(w2))) >= 0.5)

            try:
                if it["source"] == "v2ex":
                    r = await c.get("https://www.sov2ex.com/api/search", params={"q": q, "size": 3})
                    if r.status_code == 200:
                        for h in r.json().get("hits") or []:
                            src = h.get("_source") or {}
                            cr = src.get("created")
                            if cr and _similar(src.get("title", "")) and (earlier_ts is None or cr < earlier_ts):
                                earlier_ts = float(cr)
                elif it["source"] == "linuxdo":
                    r = await c.get(f"https://linux.do/search.json?q={quote(q)}")
                    if r.status_code == 200 and "json" in (r.headers.get("content-type") or ""):
                        for t in (r.json().get("topics") or [])[:3]:
                            if t.get("created_at") and _similar(t.get("title", "")):
                                cr = parse_time(t["created_at"])
                                if earlier_ts is None or cr < earlier_ts:
                                    earlier_ts = cr
                else:
                    r = await c.get("https://hn.algolia.com/api/v1/search", params={"query": q, "hitsPerPage": 3})
                    if r.status_code == 200:
                        for h in r.json().get("hits") or []:
                            cr = h.get("created_at_i")
                            if cr and _similar(h.get("title", "")) and (earlier_ts is None or cr < earlier_ts):
                                earlier_ts = float(cr)
            except Exception:
                continue
            # 检查：1) 源站更早发布时间 vs 记录时间，或 2) 本轮拉取发现发布时间已落后抓取时间 > 24h
            lag_h = 0.0
            if earlier_ts and it["published_at"] - earlier_ts > 24 * 3600:
                lag_h = round((it["published_at"] - earlier_ts) / 3600, 1)
            elif it["fetched_at"] - it["published_at"] > 24 * 3600:
                lag_h = round((it["fetched_at"] - it["published_at"]) / 3600, 1)
            if lag_h > 24.0:
                max_lag_h = max(max_lag_h, lag_h)
                db.exe("UPDATE deals SET verified_lag_h=? WHERE id=?", (lag_h, it["id"]))
                lagged.append({"id": it["id"], "title": it["title"][:40], "source": it["source"], "lag_h": lag_h})
    return {"checked": checked, "lagged_count": len(lagged), "max_lag_h": max_lag_h, "lagged": lagged, "at": time.time()}


# ---------------- 全流程刷新：清过期 -> 抓取过滤 -> 重打分 -> 200条硬裁剪 -> 核验滞后 ----------------
def _save_meta(key: str, val) -> None:
    db.exe("INSERT OR REPLACE INTO deals_meta(key,value) VALUES(?,?)", (key, db.dumps(val)))


def _get_meta(key: str, default=None):
    r = db.one("SELECT value FROM deals_meta WHERE key=?", (key,))
    return r["value"] if r else default


def _prune_and_rescore(now: float | None = None) -> dict:
    now = now or time.time()
    # 1) 先清过期帖（普通 7 天 / 教程 30 天）+ 清理不符合当前过滤规则的旧帖
    existing = db.q("SELECT * FROM deals")
    expired = 0
    for row in existing:
        if is_wtb(row["title"]) or is_pure_help(row["title"]):
            db.exe("DELETE FROM deals WHERE id=?", (row["id"],))
            expired += 1
            continue
        evaluate(row, now)
        win = WIN_TUTORIAL if row["is_tutorial"] else WIN_NORMAL
        if now - float(row["published_at"]) > win or not passes_threshold(row):
            db.exe("DELETE FROM deals WHERE id=?", (row["id"],))
            expired += 1
        else:
            db.exe(
                "UPDATE deals SET is_tutorial=?, deal_types=?, focus_tags=?, ai_gateway=?, "
                "quality_score=?, fresh_score=?, rank_score=? WHERE id=?",
                (row["is_tutorial"], db.dumps(row["deal_types"]), db.dumps(row["focus_tags"]),
                 row["ai_gateway"], row["quality_score"], row["fresh_score"], row["rank_score"], row["id"]),
            )
    # 2) 全库硬上限 200 条：只裁掉综合排名最低的溢出部分（已读帖已 -8，会优先被裁）
    trimmed = 0
    total = db.one("SELECT COUNT(*) n FROM deals")["n"]
    if total > MAX_ITEMS:
        overflow = db.q("SELECT id FROM deals ORDER BY rank_score DESC, published_at DESC LIMIT -1 OFFSET ?", (MAX_ITEMS,))
        for r in overflow:
            db.exe("DELETE FROM deals WHERE id=?", (r["id"],))
            trimmed += 1
    return {"expired": expired, "trimmed": trimmed, "total": db.one("SELECT COUNT(*) n FROM deals")["n"]}


def _needs_zh(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    cjk = len(CJK_RE.findall(t))
    ascii_letters = sum(1 for ch in t if "a" <= ch.lower() <= "z")
    return ascii_letters >= 6 and cjk < 4


async def _gtx_translate(text: str) -> str:
    """免 Key 免费英文→中文翻译兜底（优先国内直连稳定的 MyMemory，其次 Google gtx）。"""
    t = (text or "").strip()
    if not t:
        return ""
    # 去掉纯 URL，避免干扰翻译
    clean = re.sub(r"https?://\S+", "", t).strip()
    if not clean or not _needs_zh(clean):
        return ""
    async with client(timeout=10) as c:
        # 1) MyMemory（国内直连稳定，无需代理、无需 Key）
        try:
            r = await c.get(
                "https://api.mymemory.translated.net/get",
                params={"q": clean[:450], "langpair": "en|zh-CN"},
            )
            if r.status_code == 200:
                tr = ((r.json().get("responseData") or {}).get("translatedText") or "").strip()
                if tr and "MYMEMORY WARNING" not in tr.upper() and CJK_RE.search(tr):
                    return tr
        except Exception:
            pass
        # 2) Google gtx 兜底
        try:
            r = await c.get(
                "https://translate.googleapis.com/translate_a/single",
                params={"client": "gtx", "sl": "auto", "tl": "zh-CN", "dt": "t", "q": clean[:450]},
            )
            if r.status_code == 200:
                j = r.json()
                parts = [seg[0] for seg in (j[0] or []) if seg and seg[0]]
                res = "".join(parts).strip()
                if res and CJK_RE.search(res):
                    return res
        except Exception:
            pass
    return ""


async def translate_english_deals(limit: int = 40) -> int:
    """将英文羊毛帖标题和摘要自动翻译成通俗中文，缓存到 extra.title_zh / extra.summary_zh。"""
    rows = db.q("SELECT id, title, summary, extra FROM deals ORDER BY rank_score DESC, published_at DESC")
    todo = []
    for r in rows:
        ex = r.get("extra") if isinstance(r.get("extra"), dict) else {}
        need_t = _needs_zh(r.get("title", "")) and not ex.get("title_zh")
        need_s = _needs_zh(r.get("summary", "")) and r.get("summary", "").strip() != r.get("title", "").strip() and not ex.get("summary_zh")
        if need_t or need_s:
            todo.append(r)
        if len(todo) >= limit:
            break
    if not todo:
        return 0

    done = 0
    remaining: list[dict] = []

    if llm.has_key():
        for i in range(0, len(todo), 12):
            batch = todo[i:i + 12]
            payload = {}
            for r in batch:
                t = (r.get("title") or "").strip()
                s = (r.get("summary") or "").strip()
                payload[r["id"]] = {"t": t[:220], "s": (s[:280] if s and s != t else "")}
            prompt = (
                "将以下英文技术/羊毛帖子的标题(t)和摘要(s)翻译成简洁自然的中文，方便中国用户一眼看懂有什么免费/优惠/工具。"
                "保留 GPT/Claude/Gemini/VPS/API/Magpie/CC Switch 等专有名词；s 为空时保持空字符串。"
                "严格返回 JSON 对象，key 与输入完全一致，value 为 {\"t\": \"中文标题\", \"s\": \"中文摘要\"}：\n"
                + json.dumps(payload, ensure_ascii=False)
            )
            try:
                raw = await llm.chat(
                    [{"role": "system", "content": "你是精准的技术资讯中文翻译，只输出严格 JSON。"},
                     {"role": "user", "content": prompt}],
                    json_mode=True, temperature=0.2,
                )
                res = llm.parse_json(raw)
                for r in batch:
                    tr = res.get(r["id"])
                    if not isinstance(tr, dict) or not (tr.get("t") or "").strip():
                        remaining.append(r)
                        continue
                    ex = r.get("extra") if isinstance(r.get("extra"), dict) else {}
                    ex["title_zh"] = tr["t"].strip()
                    if (tr.get("s") or "").strip():
                        ex["summary_zh"] = tr["s"].strip()
                    db.exe("UPDATE deals SET extra=? WHERE id=?", (db.dumps(ex), r["id"]))
                    done += 1
            except Exception:
                remaining.extend(batch)
    else:
        remaining = todo

    # 免费直连翻译兜底（并发限流 4）
    if remaining:
        sem = asyncio.Semaphore(4)

        async def tr_one(r: dict) -> int:
            async with sem:
                ex = r.get("extra") if isinstance(r.get("extra"), dict) else {}
                t = (r.get("title") or "").strip()
                s = (r.get("summary") or "").strip()
                changed = False
                if _needs_zh(t) and not ex.get("title_zh"):
                    t_zh = await _gtx_translate(t)
                    if t_zh:
                        ex["title_zh"] = t_zh
                        changed = True
                if s and s != t and _needs_zh(s) and not ex.get("summary_zh"):
                    s_zh = await _gtx_translate(s)
                    if s_zh:
                        ex["summary_zh"] = s_zh
                        changed = True
                if changed:
                    db.exe("UPDATE deals SET extra=? WHERE id=?", (db.dumps(ex), r["id"]))
                    return 1
                return 0

        counts = await asyncio.gather(*(tr_one(r) for r in remaining))
        done += sum(counts)
    return done


async def refresh() -> dict:
    if _refresh_lock.locked():
        return {"ok": True, "msg": "正在刷新中"}
    async with _refresh_lock:
        now = time.time()
        # 1) 先清过期 + 重算旧帖
        _prune_and_rescore(now)

        # 2) 并发抓取 4 个公开来源
        results = await asyncio.gather(
            _fetch_linuxdo(), _fetch_v2ex(), _fetch_nodeseek(), _fetch_x_deals(),
            return_exceptions=True,
        )
        names = ["linuxdo", "v2ex", "nodeseek", "x"]
        src_stats = {}
        new_candidates: list[dict] = []
        added = 0
        for name, res in zip(names, results):
            if isinstance(res, Exception):
                src_stats[name] = {"ok": False, "fetched": 0, "kept": 0, "err": str(res)[:120]}
                continue
            kept = 0
            for it in res:
                if is_wtb(it["title"]) or is_pure_help(it["title"]):
                    continue
                if it["published_at"] is None:
                    continue
                evaluate(it, now)
                win = WIN_TUTORIAL if it["is_tutorial"] else WIN_NORMAL
                if now - float(it["published_at"]) > win:
                    continue
                if not passes_threshold(it):
                    continue
                kept += 1
                ex = db.one("SELECT id, is_read FROM deals WHERE source=? AND ext_id=?", (it["source"], it["ext_id"]))
                if ex:
                    it["is_read"] = ex["is_read"]
                    evaluate(it, now)
                    db.exe(
                        "UPDATE deals SET title=?, url=?, summary=?, fetched_at=?, is_tutorial=?, deal_types=?, "
                        "focus_tags=?, ai_gateway=?, quality_score=?, fresh_score=?, rank_score=? WHERE id=?",
                        (it["title"], it["url"], it["summary"], now, it["is_tutorial"], db.dumps(it["deal_types"]),
                         db.dumps(it["focus_tags"]), it["ai_gateway"], it["quality_score"], it["fresh_score"],
                         it["rank_score"], ex["id"]),
                    )
                else:
                    db.exe(
                        "INSERT INTO deals(id,source,ext_id,title,url,author,summary,published_at,time_estimated,"
                        "fetched_at,is_tutorial,deal_types,focus_tags,ai_gateway,quality_score,fresh_score,rank_score,is_read) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
                        (it["id"], it["source"], it["ext_id"], it["title"], it["url"], it.get("author", ""),
                         it.get("summary", ""), it["published_at"], it["time_estimated"], now, it["is_tutorial"],
                         db.dumps(it["deal_types"]), db.dumps(it["focus_tags"]), it["ai_gateway"],
                         it["quality_score"], it["fresh_score"], it["rank_score"]),
                    )
                    added += 1
                    new_candidates.append(it)
            src_stats[name] = {"ok": True, "fetched": len(res), "kept": kept}

        # 3) 最终按综合排名裁至硬上限 200 条
        pruned = _prune_and_rescore(now)

        # 4) 每轮最多对 6 条帖子做标题搜索核验滞后 (>24h 触发滞后提示)
        verify_pool = new_candidates or db.q("SELECT * FROM deals ORDER BY fetched_at DESC LIMIT 6")
        lag_report = await _verify_lag(verify_pool[:6])

        # 5) 自动将英文帖子翻译成中文并缓存到 extra
        translated = 0
        try:
            translated = await translate_english_deals(limit=24)
        except Exception as e:
            print(f"[deals] auto translate err: {e}")

        # 6) 高分新羊毛/AI网关命中时触发推送中枢秒推
        if new_candidates:
            try:
                from . import notify
                fresh_rows = db.q(
                    f"SELECT * FROM deals WHERE id IN ({','.join('?' * len(new_candidates))})",
                    [x["id"] for x in new_candidates],
                )
                for fr in fresh_rows:
                    ex = fr.get("extra") if isinstance(fr.get("extra"), dict) else {}
                    fr["title_zh"] = ex.get("title_zh") or ""
                await notify.notify_hot_deals(fresh_rows)
            except Exception as e:
                print(f"[deals] notify err: {e}")

        summary = {"at": now, "added": added, "translated": translated, "sources": src_stats, "prune": pruned, "lag": lag_report}
        _save_meta("last_refresh", summary)
        return summary


def set_read(deal_id: str, is_read: bool) -> dict:
    row = db.one("SELECT * FROM deals WHERE id=?", (deal_id,))
    if not row:
        raise KeyError(deal_id)
    row["is_read"] = 1 if is_read else 0
    evaluate(row)
    db.exe("UPDATE deals SET is_read=?, fresh_score=?, rank_score=? WHERE id=?",
           (row["is_read"], row["fresh_score"], row["rank_score"], deal_id))
    return {"ok": True, "is_read": row["is_read"], "rank_score": row["rank_score"]}


def query_deals(read: int = 0, source: str = "", dtype: str = "", focus: str = "", q: str = "") -> dict:
    now = time.time()
    all_rows = db.q("SELECT * FROM deals ORDER BY rank_score DESC, published_at DESC")
    # 统计 7 天重点词计数 & 顶部三个数字
    cut7 = now - WIN_NORMAL
    cut24 = now - 86400
    focus_7d = {k: 0 for k, _ in FOCUS_WORDS}
    ai_gw_7d = 0
    unread_cnt = 0
    read_cnt = 0
    featured: list[dict] = []

    for r in all_rows:
        ex = r.get("extra") if isinstance(r.get("extra"), dict) else {}
        r["title_zh"] = ex.get("title_zh") or ""
        r["summary_zh"] = ex.get("summary_zh") or ""
        if r["is_read"]:
            read_cnt += 1
        else:
            unread_cnt += 1
            # 今日精选：非估算时间 + 24h 内 + 未读 + 高综合分
            if not r["time_estimated"] and float(r["published_at"]) >= cut24 and len(featured) < 5:
                featured.append(r)
        if float(r["published_at"]) >= cut7:
            for ft in (r.get("focus_tags") or []):
                if ft in focus_7d:
                    focus_7d[ft] += 1
            if r.get("ai_gateway"):
                ai_gw_7d += 1

    # 应用用户筛选
    items = []
    ql = (q or "").strip().lower()
    for r in all_rows:
        if int(r["is_read"]) != int(read):
            continue
        if source and r["source"] != source:
            continue
        if dtype:
            if dtype == "教程":
                if not r["is_tutorial"]:
                    continue
            elif dtype == "AI网关":
                if not r["ai_gateway"]:
                    continue
            elif dtype not in (r.get("deal_types") or []):
                continue
        if focus:
            if focus == "AI网关":
                if not r["ai_gateway"]:
                    continue
            elif focus not in (r.get("focus_tags") or []):
                continue
        if ql and ql not in f"{r['title']} {r.get('title_zh', '')} {r.get('summary', '')} {r.get('summary_zh', '')} {r.get('author', '')}".lower():
            continue
        items.append(r)

    meta = _get_meta("last_refresh") or {}
    return {
        "total": len(all_rows),
        "limit": MAX_ITEMS,
        "unread": unread_cnt,
        "read": read_cnt,
        "featured_count": len(featured),
        "featured": featured,
        "focus_counts": [{"tag": k, "count": focus_7d[k]} for k, _ in FOCUS_WORDS],
        "ai_gateway_count": ai_gw_7d,
        "items": items,
        "last_refresh": meta,
    }


async def loop() -> None:
    """每小时自动刷新一次羊毛空间。"""
    await asyncio.sleep(10)
    while True:
        try:
            meta = _get_meta("last_refresh") or {}
            if time.time() - float(meta.get("at") or 0) >= REFRESH_INTERVAL_S - 60:
                await refresh()
        except Exception as e:
            print(f"[deals] hourly refresh error: {e}")
        await asyncio.sleep(120)
