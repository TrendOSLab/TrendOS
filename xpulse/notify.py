"""推送中枢：微信（PushPlus/Server酱/企微）、飞书、钉钉、Telegram 每日早报与高分羊毛秒推。"""
from __future__ import annotations

import asyncio
import datetime
import json
import re
import time

from . import config, db, deals
from .util import client

DEFAULT_CFG = {
    "enabled": False,
    "daily_time": "08:30",
    "instant_deals": True,
    "min_deal_score": 16.0,
    "feishu_webhook": "",
    "dingtalk_webhook": "",
    "wecom_webhook": "",
    "pushplus_token": "",
    "serverchan_key": "",
    "tg_token": "",
    "tg_chat_id": "",
}


def get_cfg() -> dict:
    r = db.one("SELECT value FROM settings WHERE key='notify'")
    saved = r["value"] if (r and isinstance(r.get("value"), dict)) else {}
    return {**DEFAULT_CFG, **saved}


def save_cfg(patch: dict) -> dict:
    cur = get_cfg()
    for k in DEFAULT_CFG:
        if k in patch:
            cur[k] = patch[k]
    db.exe("INSERT OR REPLACE INTO settings(key,value) VALUES('notify',?)", (db.dumps(cur),))
    return cur


def build_briefing() -> tuple[str, str]:
    """生成今日早报（标题, Markdown 正文），聚合全网高分选题 + 羊毛高分榜 + 全球作战台 S3/S4。"""
    today = datetime.datetime.now().strftime("%m-%d %H:%M")
    title = f"TrendOS 情报早报 · {today}"
    lines = [f"# {title}\n"]

    # 1) 今日爆款选题 Top 5
    top_items = db.q("SELECT title, source_label, score, url, extra FROM items ORDER BY score DESC, published_at DESC LIMIT 5")
    lines.append("## 🔥 今日高分爆款选题")
    if top_items:
        for i, it in enumerate(top_items, 1):
            t = ((it.get("extra") or {}).get("zh_title") or it["title"]).replace("\n", " ")[:60]
            lines.append(f"{i}. [{it['source_label']}] **{t}**（{it['score']}分）\n   {it['url']}")
    else:
        lines.append("- 暂无今日选题")

    # 2) 羊毛雷达高分未读 Top 5
    dl = deals.query_deals(read=0)
    lines.append(f"\n## 💎 羊毛雷达高分未读（共 {dl['unread']} 条）")
    for i, d in enumerate(dl["items"][:5], 1):
        t = (d.get("title_zh") or d["title"]).replace("\n", " ")[:62]
        tags = " / ".join(d.get("deal_types") or [])
        tag_s = f"[{tags}] " if tags else ""
        lines.append(f"{i}. {tag_s}**{t}**（综合 {d['rank_score']:.1f}）\n   {d['url']}")
    if not dl["items"]:
        lines.append("- 暂无未读羊毛")

    # 3) 全球作战台高危情报 Top 3
    ev_path = config.ROOT / "warroom" / "events.js"
    wr_lines = []
    if ev_path.exists():
        try:
            txt = ev_path.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"window\.EVENTS\s*=\s*(\[.*?\]);", txt, re.S)
            if m:
                arr = json.loads(m.group(1))
                arr.sort(key=lambda x: (int(x.get("sev", 1)), int(x.get("ts", 0))), reverse=True)
                for e in arr[:3]:
                    wr_lines.append(f"- [S{e.get('sev', 2)}] {e.get('title') or e.get('orig')} ({e.get('source', '')})")
        except Exception:
            pass
    if wr_lines:
        lines.append("\n## 🌍 全球作战台重点态势")
        lines.extend(wr_lines)

    return title, "\n".join(lines)


async def send_message(title: str, md_body: str, cfg: dict | None = None) -> dict:
    """并发推送到所有已配置的渠道，返回各渠道投递结果。"""
    c = cfg or get_cfg()
    results: dict[str, dict] = {}
    plain = re.sub(r"[#*_`]", "", md_body)

    async with client(timeout=12) as cl:
        async def _try(name: str, coro):
            try:
                r = await coro
                ok = 200 <= r.status_code < 300
                results[name] = {"ok": ok, "code": r.status_code, "msg": r.text[:160]}
            except Exception as e:
                results[name] = {"ok": False, "err": str(e)[:160]}

        tasks = []
        if (c.get("feishu_webhook") or "").strip():
            tasks.append(_try("飞书", cl.post(c["feishu_webhook"].strip(), json={"msg_type": "text", "content": {"text": f"{title}\n\n{plain}"}})))
        if (c.get("dingtalk_webhook") or "").strip():
            tasks.append(_try("钉钉", cl.post(c["dingtalk_webhook"].strip(), json={"msgtype": "markdown", "markdown": {"title": title, "text": md_body}})))
        if (c.get("wecom_webhook") or "").strip():
            tasks.append(_try("企业微信", cl.post(c["wecom_webhook"].strip(), json={"msgtype": "markdown", "markdown": {"content": md_body[:4000]}})))
        if (c.get("pushplus_token") or "").strip():
            tasks.append(_try("PushPlus微信", cl.post("https://www.pushplus.plus/send", json={"token": c["pushplus_token"].strip(), "title": title, "content": md_body, "template": "markdown"})))
        if (c.get("serverchan_key") or "").strip():
            key = c["serverchan_key"].strip()
            tasks.append(_try("Server酱微信", cl.post(f"https://sctapi.ftqq.com/{key}.send", data={"title": title, "desp": md_body})))
        if (c.get("tg_token") or "").strip() and (c.get("tg_chat_id") or "").strip():
            url = f"https://api.telegram.org/bot{c['tg_token'].strip()}/sendMessage"
            tasks.append(_try("Telegram", cl.post(url, json={"chat_id": c["tg_chat_id"].strip(), "text": f"{title}\n\n{plain[:3800]}", "disable_web_page_preview": True})))

        if not tasks:
            return {"ok": False, "msg": "请至少配置一个推送渠道（飞书 / 钉钉 / 微信 / Telegram）", "channels": {}}
        await asyncio.gather(*tasks)

    any_ok = any(v.get("ok") for v in results.values())
    _log_push(title, any_ok, results)
    return {"ok": any_ok, "channels": results}


def _log_push(title: str, ok: bool, results: dict) -> None:
    r = db.one("SELECT value FROM settings WHERE key='notify_log'")
    logs = r["value"] if (r and isinstance(r.get("value"), list)) else []
    logs.insert(0, {"at": time.time(), "title": title, "ok": ok, "channels": results})
    db.exe("INSERT OR REPLACE INTO settings(key,value) VALUES('notify_log',?)", (db.dumps(logs[:20]),))


def get_logs() -> list[dict]:
    r = db.one("SELECT value FROM settings WHERE key='notify_log'")
    return r["value"] if (r and isinstance(r.get("value"), list)) else []


async def notify_hot_deals(new_items: list[dict]) -> None:
    """高分新羊毛/AI网关命中时秒推。"""
    c = get_cfg()
    if not c.get("enabled") or not c.get("instant_deals") or not new_items:
        return
    min_sc = float(c.get("min_deal_score") or 16.0)
    hits = [it for it in new_items if float(it.get("rank_score") or 0) >= min_sc or it.get("ai_gateway")]
    if not hits:
        return
    lines = []
    for it in hits[:5]:
        t = (it.get("title_zh") or it.get("title") or "").replace("\n", " ")[:70]
        lines.append(f"- **{t}**（综合 {float(it.get('rank_score') or 0):.1f}）\n  {it.get('url', '')}")
    await send_message(f"⚡ 羊毛雷达高分警报（{len(hits)} 条新发现）", "\n".join(lines), c)


async def loop() -> None:
    """后台每日定时早报循环。"""
    await asyncio.sleep(20)
    last_sent_day = ""
    while True:
        try:
            c = get_cfg()
            if c.get("enabled"):
                now_dt = datetime.datetime.now()
                day_key = now_dt.strftime("%Y-%m-%d")
                target = (c.get("daily_time") or "08:30").strip()
                if day_key != last_sent_day and now_dt.strftime("%H:%M") == target:
                    title, body = build_briefing()
                    await send_message(title, body, c)
                    last_sent_day = day_key
        except Exception as e:
            print(f"[notify] loop err: {e}")
        await asyncio.sleep(30)
