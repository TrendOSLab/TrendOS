"""OpenCLI 超级采集引擎桥接层（可选增强：本机已装 @jackwener/opencli 自动启用，未装则无缝降级）。

支持通过用户本机 Chrome 已登录态，以确定性 JSON 命令直接打通：
- 低粉爆文深度挖词：xiaohongshu / douyin / twitter
- 选品库实时采集：xianyu（闲鱼）/ xiaohongshu
- 对标博主爆款自动抓取：xiaohongshu / douyin / twitter / bilibili
- 羊毛空间 V2EX 稳定补充通道：v2ex latest / hot
- B站 / 小宇宙播客干货一键导入多图生成器
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import time
from pathlib import Path

from . import config, db, scoring
from .util import parse_heat, parse_time, short_hash


def find_bin() -> str | None:
    local = config.ROOT / "node_modules" / ".bin" / "opencli"
    if local.exists():
        return str(local)
    return shutil.which("opencli")


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(k, None)
    px = config.active_proxy()
    if px:
        env["HTTPS_PROXY"] = px
        env["HTTP_PROXY"] = px
    return env


async def _exec(args: list[str], timeout: int = 35) -> tuple[int, str, str]:
    exe = find_bin()
    if not exe:
        return -1, "", "未安装 @jackwener/opencli"
    proc = await asyncio.create_subprocess_exec(
        exe, *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=_clean_env(),
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return -2, "", f"执行超时（>{timeout}s），请确认 Chrome 已打开且 OpenCLI 插件处于连接状态"
    return proc.returncode or 0, out.decode(errors="ignore"), err.decode(errors="ignore")


async def run_json(args: list[str], timeout: int = 35) -> dict:
    code, out, err = await _exec([*args, "-f", "json"], timeout=timeout)
    if code == -1:
        return {"ok": False, "err": "本机未安装 opencli，请先运行 npm install -g @jackwener/opencli"}
    if code == -2:
        return {"ok": False, "err": err}
    raw = out.strip()
    a, b = raw.find("{"), raw.rfind("}")
    if a != -1 and b != -1:
        try:
            j = json.loads(raw[a:b + 1])
            if isinstance(j, dict):
                if j.get("ok") is False:
                    em = (j.get("error") or {}).get("message") or str(j.get("error") or "")
                    if any(k in em.lower() for k in ("daemon", "bridge", "extension", "browser", "connect", "chrome", "login")):
                        em = f"Chrome 桥接未连接或未登录该网站（请先打开 Chrome 并启用 OpenCLI 插件）。原始提示：{em[:120]}"
                    return {"ok": False, "err": em}
                return {"ok": True, "data": j.get("data", j)}
        except Exception:
            pass
    # 有些命令直接返回 JSON 数组
    la, lb = raw.find("["), raw.rfind("]")
    if la != -1 and lb != -1:
        try:
            return {"ok": True, "data": json.loads(raw[la:lb + 1])}
        except Exception:
            pass
    msg = (err or raw or f"退出码 {code}").strip()[:220]
    if any(k in msg.lower() for k in ("daemon", "bridge", "extension", "connect", "chrome")):
        msg = f"请先在 Chrome 中安装并连接 OpenCLI 浏览器插件，保持目标网站已登录。({msg[:100]})"
    return {"ok": False, "err": msg}


def _extract_rows(data) -> list[dict]:
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for k in ("items", "results", "notes", "posts", "videos", "list", "data", "topics", "episodes"):
            v = data.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


async def status() -> dict:
    exe = find_bin()
    if not exe:
        return {
            "installed": False,
            "version": "",
            "bin": "",
            "total_commands": 0,
            "sites": ["xiaohongshu", "douyin", "twitter", "v2ex", "xianyu", "bilibili", "xiaoyuzhou"],
            "guide": "运行 npm install -g @jackwener/opencli 并在 Chrome 安装 OpenCLI 桥接插件即可启用。",
        }
    _, ver_out, _ = await _exec(["--version"], timeout=6)
    version = ver_out.strip().splitlines()[-1] if ver_out.strip() else "installed"
    r = await run_json(["list"], timeout=8)
    total_cmds = 0
    if r.get("ok") and isinstance(r.get("data"), dict):
        total_cmds = int(r["data"].get("total") or len(r["data"].get("commands") or []))
    return {
        "installed": True,
        "version": version,
        "bin": exe,
        "total_commands": total_cmds,
        "sites": ["xiaohongshu", "douyin", "twitter", "v2ex", "xianyu", "bilibili", "xiaoyuzhou"],
        "guide": "已内置 OpenCLI v" + version + "。在 Chrome 安装 OpenCLI 浏览器扩展并登录小红书/抖音/闲鱼/X 后，所有深度采集按钮即可直连真实数据。",
    }


async def mine_burst(platform: str, query: str, limit: int = 15) -> dict:
    """用 OpenCLI 深度搜索小红书 / 抖音 / X 真实爆文并入库。"""
    plat = (platform or "xiaohongshu").lower()
    cmd_map = {
        "xiaohongshu": ("xiaohongshu", "xhs", "小红书(OpenCLI)"),
        "xhs": ("xiaohongshu", "xhs", "小红书(OpenCLI)"),
        "douyin": ("douyin", "douyin", "抖音(OpenCLI)"),
        "twitter": ("twitter", "x", "X(OpenCLI)"),
        "x": ("twitter", "x", "X(OpenCLI)"),
    }
    site, src_key, src_label = cmd_map.get(plat, ("xiaohongshu", "xhs", "小红书(OpenCLI)"))
    r = await run_json([site, "search", query, "--limit", str(limit)], timeout=35)
    if not r.get("ok"):
        return r
    rows = _extract_rows(r.get("data"))
    added = 0
    now = time.time()
    for row in rows[:limit]:
        title = str(row.get("title") or row.get("desc") or row.get("text") or row.get("content") or "").strip()
        if not title:
            continue
        url = str(row.get("url") or row.get("link") or row.get("noteUrl") or "").strip()
        ext_id = str(row.get("id") or row.get("noteId") or row.get("awemeId") or short_hash(url or title))
        likes = parse_heat(row.get("likes") or row.get("likedCount") or row.get("diggCount") or row.get("favoriteCount") or 0)
        comments = parse_heat(row.get("comments") or row.get("commentCount") or 0)
        heat = max(likes, likes + comments * 3, 100)
        author = str(row.get("author") or row.get("nickname") or row.get("user") or "").strip()
        img = str(row.get("cover") or row.get("image") or row.get("thumbnail") or "").strip()
        pub = parse_time(row.get("createdAt") or row.get("publishedAt") or row.get("time")) if (row.get("createdAt") or row.get("publishedAt")) else now
        it = {
            "id": f"oc:{src_key}:{ext_id}",
            "source": src_key,
            "source_label": src_label,
            "ext_id": ext_id,
            "title": title[:200],
            "content": str(row.get("content") or row.get("desc") or title)[:800],
            "author": author[:80],
            "author_handle": author[:60],
            "url": url,
            "image": img,
            "video": "",
            "heat": heat,
            "metrics": {"likes": likes, "comments": comments, "via": "opencli"},
            "published_at": pub,
            "fetched_at": now,
            "extra": {"via": "opencli", "query": query},
        }
        scoring.score_item(it)
        if db.upsert_item(it):
            added += 1
    return {"ok": True, "fetched": len(rows), "added": added, "site": site, "msg": f"OpenCLI 从 {src_label} 抓到 {len(rows)} 条，新入库 {added} 条"}


async def mine_products(source: str, query: str, limit: int = 15) -> dict:
    """用 OpenCLI 抓闲鱼 / 小红书高变现虚拟资料与商品入选品库。"""
    site = "xianyu" if source in ("xianyu", "goofish", "闲鱼") else "xiaohongshu"
    r = await run_json([site, "search", query, "--limit", str(limit)], timeout=35)
    if not r.get("ok"):
        return r
    rows = _extract_rows(r.get("data"))
    added = 0
    now = time.time()
    for row in rows[:limit]:
        title = str(row.get("title") or row.get("desc") or "").strip()[:140]
        if not title:
            continue
        if db.one("SELECT id FROM products WHERE title=?", (title,)):
            continue
        price = str(row.get("price") or row.get("priceText") or "").strip()
        if price and not price.startswith("¥") and any(c.isdigit() for c in price):
            price = "¥" + price
        shop = str(row.get("seller") or row.get("author") or row.get("shop") or row.get("nickname") or ("闲鱼热卖" if site == "xianyu" else "小红书精选")).strip()
        url = str(row.get("url") or row.get("link") or "").strip()
        sales = str(row.get("wants") or row.get("sales") or row.get("likes") or "").strip()
        db.exe(
            "INSERT INTO products(title,shop,category,price,sales,url,note,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (title, shop[:60], f"OpenCLI·{query[:12]}", price[:24], sales[:30], url, f"来自 OpenCLI ({site})", now),
        )
        added += 1
    return {"ok": True, "fetched": len(rows), "added": added, "msg": f"OpenCLI ({site}) 抓取 {len(rows)} 条，新增选品 {added} 件"}


async def mine_competitor(platform: str, query: str, limit: int = 10) -> dict:
    """抓取对标博主/关键词的高赞代表标题，用于自动建档拆解。"""
    pmap = {"小红书": "xiaohongshu", "抖音": "douyin", "X": "twitter", "B站": "bilibili"}
    site = pmap.get(platform, "xiaohongshu")
    r = await run_json([site, "search", query, "--limit", str(limit)], timeout=35)
    if not r.get("ok"):
        return r
    rows = _extract_rows(r.get("data"))
    titles = []
    for row in rows[:limit]:
        t = str(row.get("title") or row.get("desc") or row.get("text") or "").strip().replace("\n", " ")
        if t and t not in titles:
            titles.append(t[:120])
    return {"ok": True, "titles": titles, "count": len(titles)}


async def fetch_media_seed(platform: str, query: str) -> dict:
    """从 B站 / 小宇宙播客拉取热门干货素材，一键灌入小红书多图生成器。"""
    if platform == "xiaoyuzhou":
        r = await run_json(["xiaoyuzhou", "podcast", query], timeout=35)
    else:
        r = await run_json(["bilibili", "search", query, "--limit", "6"], timeout=35)
    if not r.get("ok"):
        return r
    rows = _extract_rows(r.get("data"))
    if not rows:
        return {"ok": False, "err": "未检索到相关素材"}
    blocks = [f"{query} · 热门干货精选\n提炼自 {'小宇宙播客' if platform == 'xiaoyuzhou' else 'B站高赞内容'}"]
    for i, row in enumerate(rows[:5], 1):
        t = str(row.get("title") or row.get("name") or "").strip()
        d = str(row.get("description") or row.get("desc") or row.get("summary") or row.get("author") or "").strip()
        if t:
            blocks.append(f"0{i}｜{t[:42]}\n{(d or t)[:160]}")
    return {"ok": True, "text": "\n\n".join(blocks), "count": len(rows)}


async def fetch_v2ex_deals() -> list[dict]:
    """羊毛空间 V2EX OpenCLI 补充通道（仅在直连/代理返回 0 条时作为兜底）。"""
    if not find_bin():
        return []
    out: list[dict] = []
    seen: set[str] = set()
    now = time.time()
    for sub in ("latest", "hot"):
        r = await run_json(["v2ex", sub], timeout=20)
        if not r.get("ok"):
            continue
        for row in _extract_rows(r.get("data")):
            tid = str(row.get("id") or "").strip()
            title = str(row.get("title") or "").strip()
            created = row.get("created") or row.get("createdAt") or row.get("publishedAt")
            if not tid or tid in seen or not title or not created:
                continue
            seen.add(tid)
            out.append({
                "id": f"v2ex:{tid}",
                "source": "v2ex",
                "ext_id": tid,
                "title": title,
                "url": str(row.get("url") or f"https://www.v2ex.com/t/{tid}"),
                "author": str(row.get("member") or row.get("author") or ""),
                "summary": str(row.get("content") or row.get("summary") or "")[:300],
                "published_at": parse_time(created),
                "time_estimated": 0,
                "fetched_at": now,
            })
    return out
