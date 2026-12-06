"""看图写4轨（支持爆款基因库 few-shot 复用）+ 神评猎击 + 英文标题批量中文摘要."""
from __future__ import annotations

import re
import time

from . import config, db, llm
from .util import fmt_num

SYSTEM = """你是一名中文社媒爆款操盘手，擅长把一条热点素材改写成多平台原创内容。
原则：
- 不编造事实，素材里没有的数据不要写；不确定就用"据说/网传"。
- 前 3 秒钩子最重要：冲突、反差、数字、利益点。
- 每个平台遵守各自语感：X 简短有态度；小红书口语+emoji+分点+SEO 标签；抖音口播口语化，60-90 秒，约 220-320 字，开头一句话抓人。
- 链接只放在 X 二楼。不要输出任何政治敏感、色情、赌博内容。
只输出 JSON。"""

TEMPLATE = """素材来源：{source}
作者：{author}
标题：{title}
正文：{content}
热度：{heat}
链接：{url}
{few_shot}
请输出 JSON，字段：
{{
 "hook": "前3秒黄金钩子（一句话）",
 "keyframe": "前3秒画面建议",
 "x_main": "X 主帖（中文，<=200字，0外链，结尾抛一个问题引互动）",
 "x_main_en": "X 主帖英文版（双语用）",
 "x_reply": "X 二楼（放来源链接和补充说明）",
 "xhs_title": "小红书标题（<=20字，含emoji）",
 "xhs_body": "小红书正文（分点、emoji、结尾带5-8个#标签）",
 "douyin_title": "抖音标题（<=30字，含2-3个#话题）",
 "douyin_script": "抖音/视频口播稿（纯口播文字，不要分镜标注）",
 "yt_title": "YouTube/视频号标题",
 "yt_desc": "YouTube/视频号简介",
 "cover_text": "封面大字（<=12字）",
 "tags": ["标签1","标签2"]
}}"""


def _gene_examples(exclude_id: str) -> str:
    """从「爆款基因库」(status='starred') 取最近 3 条已改写案例作为风格 few-shot。"""
    rows = db.q(
        "SELECT i.title, r.data FROM items i JOIN rewrites r ON r.item_id=i.id "
        "WHERE i.status='starred' AND i.id!=? ORDER BY r.created_at DESC LIMIT 3",
        (exclude_id,),
    )
    if not rows:
        return ""
    blocks = []
    for idx, row in enumerate(rows, 1):
        d = row["data"] or {}
        if d.get("_fallback"):
            continue
        blocks.append(f"参考风格{idx}｜钩子：{d.get('hook', '')}｜X主帖：{(d.get('x_main') or '')[:120]}")
    if not blocks:
        return ""
    return "\n以下是用户收藏的「爆款基因库」风格参考，请学习其语气与节奏（不要照抄内容）：\n" + "\n".join(blocks) + "\n"


def _fallback(it: dict) -> dict:
    title = re.sub(r"^【[^】]+】", "", it["title"]).strip()
    body = (it.get("content") or title).strip()
    cat = it.get("category") or "泛流量"
    tags = ["#热点", f"#{cat.replace(' ', '')}", f"#{it.get('source_label', '全网热榜').replace(' ', '')}"]
    return {
        "hook": f"刚刷到的爆点：{title[:26]}",
        "keyframe": "素材实证画面特写 + 顶部醒目黄字大标题",
        "x_main": f"刚看到一个很有意思的热点：{title}\n\n{body[:120]}\n\n如果是你，你会怎么看这件事？",
        "x_main_en": f"Trending now: {title}\n\nWhat do you think?",
        "x_reply": f"原帖/项目传送门：{it['url']}",
        "xhs_title": f"🔥{title[:16]}",
        "xhs_body": f"姐妹/兄弟们，今天刷到这个太火了👇\n\n✅ 核心看点：{title}\n✅ 详细信息：{body[:240]}\n\n你们觉得靠谱吗？评论区聊聊～\n\n{' '.join(tags)}",
        "douyin_title": f"{title[:22]} {' '.join(tags[:2])}",
        "douyin_script": f"刚刷到一个全网爆火的消息：{title}。简单来说，{body[:200]}。看完你有什么想法？评论区说说你的看法，点赞收藏不迷路。",
        "yt_title": title[:60],
        "yt_desc": f"{title}\n\n{body[:400]}\n\n来源：{it['url']}",
        "cover_text": title[:12],
        "tags": tags,
        "_fallback": True,
    }


async def rewrite(item_id: str, force: bool = False) -> dict:
    if not force:
        r = db.one("SELECT data FROM rewrites WHERE item_id=?", (item_id,))
        if r and not (r["data"] or {}).get("_fallback"):
            return r["data"]
    it = db.one("SELECT * FROM items WHERE id=?", (item_id,))
    if not it:
        raise KeyError(item_id)
    if not llm.configured():
        data = _fallback(it)
    else:
        prompt = TEMPLATE.format(
            source=it["source_label"], author=it.get("author") or "", title=it["title"],
            content=(it.get("content") or "")[:1500], heat=fmt_num(it.get("heat") or 0),
            url=it["url"], few_shot=_gene_examples(item_id),
        )
        user: list | str = prompt
        vision = bool(it.get("image")) and bool(config.get()["llm"].get("vision_model")) and llm.has_key()
        if vision:
            user = [{"type": "text", "text": prompt + "\n（附图是素材配图，请结合画面写钩子和封面字）"},
                    {"type": "image_url", "image_url": {"url": it["image"]}}]
        try:
            raw = await llm.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], vision=vision)
            data = llm.parse_json(raw)
            data["_used_genes"] = bool(_gene_examples(item_id))
            data["_model"] = llm.label()
        except Exception:
            data = _fallback(it)  # AI 通道异常时降级模板，不阻断流程
    db.exe("INSERT OR REPLACE INTO rewrites(item_id,data,created_at) VALUES(?,?,?)", (item_id, db.dumps(data), time.time()))
    return data


COMMENT_PROMPT = """下面是一条正在爆的推文/帖子。请写 5 条可以抢"神评"位置的回复候选，要求：
- 每条 <= 60 字，风格各异：①补充干货 ②幽默反转 ③提出好问题 ④犀利观点 ⑤英文版
- 不引战、不人身攻击、不带链接
帖子作者：{author}
内容：{title}
输出 JSON：{{"comments":[{{"style":"补充干货","text":"..."}}]}}"""


async def comments(item_id: str, force: bool = False) -> dict:
    if not force:
        r = db.one("SELECT data FROM comments WHERE item_id=?", (item_id,))
        if r:
            return r["data"]
    it = db.one("SELECT * FROM items WHERE id=?", (item_id,))
    if not llm.configured():
        t = (it["title"] or "")[:30]
        data = {"comments": [
            {"style": "提出好问题", "text": f"好奇问一下，关于「{t}」实际落地最大的坑是什么？"},
            {"style": "犀利观点", "text": "信息量很大，但真正决定上限的往往不是工具本身，而是谁先拿去跑通闭环。"},
            {"style": "幽默反转", "text": "收藏夹吃灰清单又喜提一位重磅嘉宾，这次我一定打开看（大概）。"},
            {"style": "英文版", "text": "Solid take. Curious how this holds up in production at scale."},
        ], "_fallback": True}
    else:
        try:
            raw = await llm.chat([{"role": "user", "content": COMMENT_PROMPT.format(author=it.get("author"), title=it["content"][:1000])}])
            data = llm.parse_json(raw)
        except Exception as e:
            data = {"comments": [{"style": "提示", "text": f"AI 通道繁忙，请稍后点「换一批」重试（{str(e)[:40]}）"}], "_fallback": True}
    db.exe("INSERT OR REPLACE INTO comments(item_id,data,created_at) VALUES(?,?,?)", (item_id, db.dumps(data), time.time()))
    return data


def _is_english(s: str) -> bool:
    if not s:
        return False
    zh = len(re.findall(r"[\u4e00-\u9fff]", s))
    en = len(re.findall(r"[A-Za-z]", s))
    return en > 12 and zh < 4


async def translate_batch(limit: int = 20) -> int:
    """批量把未翻译的英文热点标题翻译成一行中文大白话，存入 extra.zh_title。"""
    if not llm.configured():
        raise RuntimeError("请先在「数据与设置」配置 LLM API Key")
    rows = db.q("SELECT id, title, extra FROM items WHERE status!='ignored' ORDER BY score DESC, published_at DESC LIMIT 120")
    todo = []
    for r in rows:
        extra = r["extra"] if isinstance(r["extra"], dict) else {}
        if not extra.get("zh_title") and _is_english(r["title"]):
            todo.append(r)
        if len(todo) >= limit:
            break
    if not todo:
        return 0
    lines = "\n".join(f"{i}. {r['title'][:160]}" for i, r in enumerate(todo))
    prompt = (
        "把下面每条英文科技/社媒标题翻译成一句吸引眼球的中文大白话摘要（每条 <=28 字，保留项目名/专有名词）。\n"
        f"输出 JSON：{{\"items\": {{\"0\": \"中文摘要\", ...}}}}\n\n{lines}"
    )
    raw = await llm.chat([{"role": "user", "content": prompt}], temperature=0.3)
    mapped = (llm.parse_json(raw).get("items") or {})
    done = 0
    for i, r in enumerate(todo):
        zh = mapped.get(str(i))
        if zh:
            extra = r["extra"] if isinstance(r["extra"], dict) else {}
            extra["zh_title"] = zh.strip()
            db.exe("UPDATE items SET extra=? WHERE id=?", (db.dumps(extra), r["id"]))
            done += 1
    return done
