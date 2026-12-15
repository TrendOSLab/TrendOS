"""Creator Hub: 多后端与号池管理 (文字 + 生图) · 双协议自适应 AI 文生图引擎 · 模板中心 · 提示词库 · 灵感裂变 · 创作记录."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import math
import random
import re
import time
from pathlib import Path
from urllib.parse import quote

import httpx

from . import config, db

# ---------------------------------------------------------------------------
# 1. 快捷供应商与本机号池预设（对齐并超越拍片哥工作台）
# ---------------------------------------------------------------------------
QUICK_PROVIDERS: list[dict] = [
    {
        "id": "chatgpt2api_local",
        "label": "ChatGPT2API 号池 (本机)",
        "badge": "本机号池",
        "base_url": "http://127.0.0.1:5005/v1",
        "text_model": "gpt-4o",
        "image_model": "gpt-image-1",
        "hint": "兼容本机 ChatGPT2API / Sora / 逆向号池（常见端口 5005 / 8000 / 3040），支持文字与 Chat 流生图双协议",
    },
    {
        "id": "cliproxy_local",
        "label": "CLIProxyAPI 号池 (本机)",
        "badge": "本机网关",
        "base_url": "http://127.0.0.1:8317/v1",
        "text_model": "gpt-5",
        "image_model": "",
        "hint": "本机 CLIProxyAPI 订阅反代网关（默认端口 8317），可点「扫描本机号池」自动识别模型",
    },
    {
        "id": "dashscope",
        "label": "通义万相 (阿里云 DashScope)",
        "badge": "云端生图",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "text_model": "qwen-plus",
        "image_model": "wanx2.1-t2i-turbo",
        "hint": "阿里云百炼 API Key（sk-...），支持通义万相 2.1 极速生图与通义千问文字模型",
    },
    {
        "id": "cogview",
        "label": "智谱 CogView",
        "badge": "含免费额度",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "text_model": "glm-4-flash",
        "image_model": "cogview-3-flash",
        "hint": "智谱开放平台 API Key，cogview-3-flash（生图）与 glm-4-flash（文字）均提供免费调用！",
    },
    {
        "id": "siliconflow",
        "label": "硅基流动 SiliconFlow",
        "badge": "免费 Kolors",
        "base_url": "https://api.siliconflow.cn/v1",
        "text_model": "Qwen/Qwen2.5-72B-Instruct",
        "image_model": "Kwai-Kolors/Kolors",
        "hint": "硅基流动 API Key，Kwai-Kolors/Kolors 可免费高清中文生图，亦支持 FLUX.1-schnell",
    },
    {
        "id": "volc_seedream",
        "label": "即梦/豆包 (火山方舟)",
        "badge": "中文海报强",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "text_model": "doubao-1-5-pro-32k-250115",
        "image_model": "doubao-seedream-3-0-t2i-250415",
        "hint": "火山方舟 API Key，即梦同源 Seedream 3.0 中文意境与人物质感极佳",
    },
    {
        "id": "deepseek",
        "label": "DeepSeek 官方 API",
        "badge": "高性价比文案",
        "base_url": "https://api.deepseek.com/v1",
        "text_model": "deepseek-chat",
        "image_model": "",
        "hint": "DeepSeek 官方开放平台 API Key（sk-...），中文爆款写作与去 AI 味性价比极高",
    },
    {
        "id": "ollama_local",
        "label": "Ollama 本机大模型 (零费用)",
        "badge": "纯离线免费",
        "base_url": "http://127.0.0.1:11434/v1",
        "text_model": "qwen2.5:7b",
        "image_model": "",
        "hint": "本机运行 Ollama（默认端口 11434，API Key 可填 ollama），完全免费且 100% 离线隐私",
    },
    {
        "id": "newapi_relay",
        "label": "NewAPI / 公益中转站",
        "badge": "通用 /v1",
        "base_url": "http://127.0.0.1:3000/v1",
        "text_model": "gpt-4o-mini",
        "image_model": "gpt-image-1",
        "hint": "支持任意 NewAPI / OneAPI / 公益中转站（填入 https://xxx/v1 与 sk-... 后可一键拉取模型列表）",
    },
]

LOCAL_POOL_PORTS: list[tuple[int, str]] = [
    (5005, "ChatGPT2API 号池"),
    (8317, "CLIProxyAPI 网关"),
    (3000, "NewAPI / OneAPI 号池"),
    (3040, "Chat2API 本机池"),
    (4000, "LiteLLM 网关"),
    (8000, "本机 AI 号池 (8000)"),
    (8080, "OmniRoute / 网关 (8080)"),
    (11434, "Ollama 本地模型"),
    (1234, "LM Studio 本地模型"),
]


def _mask_key(k: str) -> str:
    k = (k or "").strip()
    if not k:
        return ""
    if len(k) <= 8:
        return k[:2] + "****"
    return f"{k[:4]}****{k[-4:]}"


def _ensure_migrated() -> None:
    """首次升级时若旧版 settings.llm 配有 API Key，自动无损迁入文字后端池。"""
    cnt = db.one("SELECT COUNT(*) n FROM ai_backends WHERE kind='text'")["n"]
    c = config.get().get("llm") or {}
    if cnt == 0 and c.get("api_key") and c.get("base_url"):
        db.exe(
            "INSERT INTO ai_backends(kind,name,provider,base_url,api_key,model,is_active,enabled,priority,extra,created_at) "
            "VALUES('text',?,?,?,?,?,1,1,1,?,?)",
            (
                f"默认后端 ({c.get('model') or 'LLM'})",
                "custom",
                c["base_url"].rstrip("/"),
                c["api_key"],
                c.get("model") or "deepseek-chat",
                db.dumps({"vision_model": c.get("vision_model") or ""}),
                time.time(),
            ),
        )


def list_backends(kind: str = "", mask: bool = True) -> list[dict]:
    _ensure_migrated()
    if kind:
        rows = db.q(
            "SELECT * FROM ai_backends WHERE kind=? ORDER BY is_active DESC, priority ASC, id DESC",
            (kind,),
        )
    else:
        rows = db.q("SELECT * FROM ai_backends ORDER BY kind ASC, is_active DESC, priority ASC, id DESC")
    if mask:
        for r in rows:
            r["has_key"] = bool((r.get("api_key") or "").strip())
            r["api_key_masked"] = _mask_key(r.get("api_key") or "")
            r.pop("api_key", None)
    return rows


def save_backend(data: dict) -> dict:
    _ensure_migrated()
    bid = data.get("id")
    kind = "image" if data.get("kind") == "image" else "text"
    base_url = (data.get("base_url") or "").strip().rstrip("/")
    if not base_url:
        raise ValueError("请填写接口地址 Base URL（如 http://127.0.0.1:5005/v1）")
    if not base_url.startswith(("http://", "https://")):
        base_url = "https://" + base_url
    model = (data.get("model") or "").strip() or ("gpt-image-1" if kind == "image" else "gpt-4o-mini")
    name = (data.get("name") or "").strip() or re.sub(r"^https?://", "", base_url).split("/")[0]
    provider = (data.get("provider") or "custom").strip()
    raw_key = data.get("api_key")

    if bid:
        old = db.one("SELECT * FROM ai_backends WHERE id=?", (int(bid),))
        if not old:
            raise ValueError("后端不存在")
        # 未改动掩码或留空且原库有 key 时支持保留（传入 keep_key=True 或包含 ****）
        if raw_key is None or "****" in str(raw_key):
            api_key = old.get("api_key") or ""
        else:
            api_key = str(raw_key).strip()
        extra = {**(old.get("extra") or {}), **(data.get("extra") or {})}
        db.exe(
            "UPDATE ai_backends SET kind=?, name=?, provider=?, base_url=?, api_key=?, model=?, extra=? WHERE id=?",
            (kind, name, provider, base_url, api_key, model, db.dumps(extra), int(bid)),
        )
        if data.get("activate"):
            activate_backend(int(bid))
        return db.one("SELECT * FROM ai_backends WHERE id=?", (int(bid),)) or {}

    api_key = "" if (raw_key is None or "****" in str(raw_key)) else str(raw_key).strip()
    has_active = db.one("SELECT COUNT(*) n FROM ai_backends WHERE kind=? AND is_active=1", (kind,))["n"]
    is_act = 1 if (data.get("activate", True) or not has_active) else 0
    if is_act:
        db.exe("UPDATE ai_backends SET is_active=0 WHERE kind=?", (kind,))
    new_id = db.exe(
        "INSERT INTO ai_backends(kind,name,provider,base_url,api_key,model,is_active,enabled,priority,extra,created_at) "
        "VALUES(?,?,?,?,?,?,?,1,10,?,?)",
        (kind, name, provider, base_url, api_key, model, is_act, db.dumps(data.get("extra") or {}), time.time()),
    )
    return db.one("SELECT * FROM ai_backends WHERE id=?", (new_id,)) or {}


def activate_backend(bid: int) -> dict:
    row = db.one("SELECT * FROM ai_backends WHERE id=?", (bid,))
    if not row:
        raise ValueError("未找到该后端")
    db.exe("UPDATE ai_backends SET is_active=0 WHERE kind=?", (row["kind"],))
    db.exe("UPDATE ai_backends SET is_active=1, enabled=1 WHERE id=?", (bid,))
    # 同步写回 config.llm 以兼容所有旧模块显示
    if row["kind"] == "text":
        ov = db.load_settings()
        ov["llm"] = {
            **(ov.get("llm") or config.DEFAULTS["llm"]),
            "base_url": row["base_url"],
            "api_key": row["api_key"],
            "model": row["model"],
        }
        db.save_settings(ov)
        config.load(db.load_settings())
    return db.one("SELECT * FROM ai_backends WHERE id=?", (bid,)) or {}


def delete_backend(bid: int) -> None:
    row = db.one("SELECT * FROM ai_backends WHERE id=?", (bid,))
    db.exe("DELETE FROM ai_backends WHERE id=?", (bid,))
    if row and row.get("is_active"):
        nxt = db.one("SELECT id FROM ai_backends WHERE kind=? ORDER BY id DESC LIMIT 1", (row["kind"],))
        if nxt:
            activate_backend(nxt["id"])
        elif row["kind"] == "text":
            ov = db.load_settings()
            if "llm" in ov:
                ov["llm"]["api_key"] = ""
                db.save_settings(ov)
                config.load(db.load_settings())


def get_ordered_backends(kind: str = "text") -> list[dict]:
    _ensure_migrated()
    return db.q(
        "SELECT * FROM ai_backends WHERE kind=? AND enabled=1 ORDER BY is_active DESC, priority ASC, id DESC",
        (kind,),
    )


def _http_kwargs(url: str, timeout: float = 35.0) -> dict:
    kw: dict = {"timeout": timeout, "trust_env": False, "follow_redirects": True}
    low = url.lower()
    is_local = any(h in low for h in ("127.0.0.1", "localhost", "0.0.0.0", "192.168.", "10."))
    if not is_local:
        px = config.active_proxy()
        if px and any(h in low for h in ("meta.ai", "openrouter.ai", "googleapis.com", "openai.com", "anthropic.com", "groq.com", "x.ai")):
            kw["proxy"] = px
    return kw


async def scan_local_pools() -> list[dict]:
    """并发扫描本机运行的号池与本地网关（ChatGPT2API / CLIProxyAPI / NewAPI / Ollama / LM Studio）。"""
    found: list[dict] = []

    async def probe(port: int, label: str):
        base = f"http://127.0.0.1:{port}/v1"
        try:
            async with httpx.AsyncClient(timeout=1.2, trust_env=False) as cl:
                r = await cl.get(f"{base}/models")
                if r.status_code in (200, 401, 403):
                    models: list[str] = []
                    if r.status_code == 200:
                        data = r.json()
                        items = data.get("data") if isinstance(data, dict) else []
                        models = [str(m.get("id")) for m in (items or []) if isinstance(m, dict) and m.get("id")][:25]
                    found.append({
                        "port": port,
                        "name": label,
                        "base_url": base,
                        "auth_needed": r.status_code in (401, 403),
                        "models": models,
                    })
        except Exception:
            pass

    await asyncio.gather(*(probe(p, lb) for p, lb in LOCAL_POOL_PORTS))
    return found


async def fetch_remote_models(base_url: str, api_key: str = "") -> list[str]:
    base = (base_url or "").strip().rstrip("/")
    if not base:
        return []
    headers = {"Authorization": f"Bearer {api_key.strip()}"} if (api_key or "").strip() and "****" not in api_key else {}
    for use_proxy in (False, True):
        kw = _http_kwargs(base, timeout=10.0)
        if use_proxy and config.active_proxy() and "127.0.0.1" not in base and "localhost" not in base:
            kw["proxy"] = config.active_proxy()
        try:
            async with httpx.AsyncClient(**kw) as cl:
                r = await cl.get(f"{base}/models", headers=headers)
                if r.status_code == 200:
                    j = r.json()
                    items = j.get("data") if isinstance(j, dict) else (j if isinstance(j, list) else [])
                    out = [str(m.get("id")) for m in (items or []) if isinstance(m, dict) and m.get("id")]
                    if out:
                        return sorted(set(out))
        except Exception:
            continue
    return []


async def ping_backend(bid: int) -> dict:
    row = db.one("SELECT * FROM ai_backends WHERE id=?", (bid,))
    if not row:
        raise ValueError("后端不存在")
    t0 = time.time()
    base = row["base_url"].rstrip("/")
    headers = {"Content-Type": "application/json"}
    if (row.get("api_key") or "").strip():
        headers["Authorization"] = f"Bearer {row['api_key'].strip()}"
    ok = False
    detail = ""
    try:
        async with httpx.AsyncClient(**_http_kwargs(base, timeout=18.0)) as cl:
            if row["kind"] == "text":
                r = await cl.post(
                    f"{base}/chat/completions",
                    headers=headers,
                    json={"model": row["model"], "messages": [{"role": "user", "content": "请只回复OK"}], "max_tokens": 12},
                )
                if r.status_code == 200:
                    ok = True
                    detail = (r.json().get("choices") or [{}])[0].get("message", {}).get("content", "OK")[:30]
                else:
                    detail = f"HTTP {r.status_code}: {r.text[:120]}"
            else:
                # 生图后端：先轻量探活 /models，避免误扣按张计费生图点数；若无 /models 再探端点可达性
                r = await cl.get(f"{base}/models", headers=headers)
                if r.status_code == 200:
                    ok = True
                    cnt = len((r.json().get("data") or [])) if isinstance(r.json(), dict) else 0
                    detail = f"端点在线（发现 {cnt} 个模型）" if cnt else "生图端点握手正常"
                elif r.status_code in (404, 405):
                    # 部分生图专用网关无 /models（如智谱 / DashScope），检查鉴权响应
                    ok = True
                    detail = "网关可达（支持直接生图调用）"
                else:
                    detail = f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        detail = str(e)[:140]

    ms = int((time.time() - t0) * 1000)
    extra = {**(row.get("extra") or {}), "last_ok": ok, "last_ms": ms, "last_msg": detail, "checked_at": time.time()}
    db.exe("UPDATE ai_backends SET extra=? WHERE id=?", (db.dumps(extra), bid))
    return {"ok": ok, "ms": ms, "detail": detail, "id": bid, "name": row["name"]}


# ---------------------------------------------------------------------------
# 2. 双协议自适应 AI 文生图引擎（OpenAI Images + ChatGPT2API 流式生图 + DashScope + 高清兜底）
# ---------------------------------------------------------------------------
RATIO_SIZES: dict[str, tuple[int, int, str]] = {
    "16:9": (1280, 720, "1024x576"),
    "2.35:1": (1344, 576, "1344x576"),
    "3:4": (768, 1024, "768x1024"),
    "1:1": (1024, 1024, "1024x1024"),
    "9:16": (720, 1280, "576x1024"),
}

IMAGE_STYLES: dict[str, str] = {
    "holo": "futuristic VisionOS frosted glassmorphism 3D render, prismatic cyan and violet rim lighting, deep space obsidian background, ultra-clean Apple keynote aesthetic, 8k octane render, no text",
    "editorial": "minimalist New Yorker and Monocle magazine editorial illustration, sophisticated warm palette, clean geometric composition, subtle paper grain, high taste, no text",
    "xhs_photo": "authentic lifestyle photography on a sunlit wooden desk, natural morning window light, shallow depth of field, Fujifilm X100VI film simulation, cozy aesthetic, no text",
    "isometric": "3D isometric miniature diorama metaphor, studio softbox lighting, tactile matte clay and translucent acrylic materials, ultra crisp detail, no text",
    "oriental": "contemporary Neo-Chinese minimalist ink and wash art, subtle gold leaf accent, misty負space zen atmosphere, museum gallery lighting, no text",
    "cyber_blueprint": "glowing holographic engineering schematic blueprint, precision micro-grid, emerald and cyan data telemetry nodes, dark tactical background, no text",
}


def _save_image_bytes(raw: bytes, ext: str = ".png") -> str:
    h = hashlib.sha1(raw[:4096] + str(time.time()).encode()).hexdigest()[:10]
    fname = f"ai_{int(time.time())}_{h}{ext}"
    out_path = config.MEDIA / fname
    out_path.write_bytes(raw)
    return f"/files/media/{fname}"


async def _download_to_media(url: str) -> str:
    for px in (None, config.active_proxy()):
        kw: dict = {"timeout": 35.0, "trust_env": False, "follow_redirects": True}
        if px:
            kw["proxy"] = px
        try:
            async with httpx.AsyncClient(**kw) as cl:
                r = await cl.get(url)
                if r.status_code == 200 and len(r.content) > 1024:
                    ct = (r.headers.get("content-type") or "").lower()
                    ext = ".jpg" if "jpeg" in ct or "jpg" in ct else (".webp" if "webp" in ct else ".png")
                    return _save_image_bytes(r.content, ext)
        except Exception:
            continue
    raise RuntimeError("图片下载保存失败")


async def _gen_via_backend(b: dict, full_prompt: str, ratio: str) -> str:
    w, h, std_size = RATIO_SIZES.get(ratio, RATIO_SIZES["16:9"])
    base = b["base_url"].rstrip("/")
    key = (b.get("api_key") or "").strip()
    model = (b.get("model") or "gpt-image-1").strip()
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    # 1) 阿里云 DashScope 通义万相原生异步接口兼容
    if "dashscope.aliyuncs.com" in base and model.startswith("wanx"):
        ds_url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
        ds_size = f"{w}*{h}" if f"{w}*{h}" in ("1024*1024", "720*1280", "1280*720") else "1280*720"
        async with httpx.AsyncClient(timeout=60.0, trust_env=False) as cl:
            r = await cl.post(
                ds_url,
                headers={**headers, "X-DashScope-Async": "enable"},
                json={"model": model, "input": {"prompt": full_prompt}, "parameters": {"size": ds_size, "n": 1}},
            )
            r.raise_for_status()
            task_id = ((r.json().get("output") or {}).get("task_id")) or ""
            if not task_id:
                raise RuntimeError("DashScope 未返回 task_id")
            for _ in range(28):
                await asyncio.sleep(1.8)
                tr = await cl.get(f"https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}", headers=headers)
                out = tr.json().get("output") or {}
                st = out.get("task_status")
                if st == "SUCCEEDED":
                    img_url = ((out.get("results") or [{}])[0]).get("url")
                    if img_url:
                        return await _download_to_media(img_url)
                elif st in ("FAILED", "CANCELED"):
                    raise RuntimeError(out.get("message") or "通义万相生图失败")
        raise RuntimeError("通义万相生图超时")

    # 2) 标准 OpenAI /v1/images/generations（硅基流动 Kolors/Flux、智谱 CogView、火山 Seedream、NewAPI、号池）
    size_str = "1024x1024" if ("cogview" in model.lower() or "dall-e" in model.lower()) and ratio == "1:1" else (
        "1344x768" if "cogview" in model.lower() and w > h else (
        "768x1344" if "cogview" in model.lower() and h > w else std_size
    ))
    async with httpx.AsyncClient(**_http_kwargs(base, timeout=75.0)) as cl:
        try:
            r = await cl.post(
                f"{base}/images/generations",
                headers=headers,
                json={"model": model, "prompt": full_prompt, "n": 1, "size": size_str},
            )
            if r.status_code == 200:
                item = ((r.json().get("data") or [{}])[0])
                if item.get("b64_json"):
                    return _save_image_bytes(base64.b64decode(item["b64_json"]), ".png")
                if item.get("url"):
                    return await _download_to_media(item["url"])
        except Exception:
            pass

        # 3) ChatGPT2API / 逆向号池 / gpt-4o-image / sora_image 流式/对话生图协议回退！
        r2 = await cl.post(
            f"{base}/chat/completions",
            headers=headers,
            json={
                "model": model,
                "messages": [{"role": "user", "content": f"Generate an image ({ratio}): {full_prompt}"}],
            },
        )
        if r2.status_code == 200:
            content = ((r2.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            m_b64 = re.search(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)", content)
            if m_b64:
                ext = "." + ("jpg" if m_b64.group(1) == "jpeg" else m_b64.group(1))
                return _save_image_bytes(base64.b64decode(m_b64.group(2)), ext)
            m_url = re.search(r"!\[[^\]]*\]\((https?://[^\s)]+)\)", content) or re.search(r"(https?://\S+\.(?:png|jpg|jpeg|webp)\S*)", content, re.I)
            if m_url:
                return await _download_to_media(m_url.group(1))
        raise RuntimeError(f"{b['name']} 未返回有效图片 (HTTP {r2.status_code})")


def _render_holo_cover_fallback(prompt: str, ratio: str, style: str = "holo") -> str:
    """当未配置付费图片后端且免费外网不可达时，本地使用 Pillow 实时渲染高审美全息极光几何艺术图（100% 离线秒出）。"""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    w, h, _ = RATIO_SIZES.get(ratio, RATIO_SIZES["16:9"])
    palettes = {
        "holo": ((4, 9, 24), (0, 228, 255), (124, 58, 237), (0, 255, 163)),
        "editorial": ((246, 243, 236), (18, 92, 73), (217, 119, 6), (30, 41, 59)),
        "xhs_photo": ((28, 23, 22), (255, 77, 106), (251, 146, 60), (244, 114, 182)),
        "oriental": ((14, 20, 24), (45, 212, 191), (212, 175, 55), (94, 234, 212)),
    }
    bg, c1, c2, c3 = palettes.get(style, palettes["holo"])
    is_light = bg[0] > 200

    img = Image.new("RGB", (w, h), bg)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    seed = int(hashlib.md5(prompt.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    for col, rad_scale in ((c1, 0.48), (c2, 0.42), (c3, 0.36)):
        cx = rng.randint(int(w * 0.18), int(w * 0.82))
        cy = rng.randint(int(h * 0.18), int(h * 0.82))
        rad = int(min(w, h) * rad_scale)
        od.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(*col, 95 if not is_light else 55))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(48, min(w, h) // 9)))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)

    draw = ImageDraw.Draw(img)
    grid_col = (0, 240, 255, 22) if not is_light else (20, 20, 20, 16)
    step = max(48, min(w, h) // 12)
    for x in range(0, w, step):
        draw.line([(x, 0), (x, h)], fill=grid_col, width=1)
    for y in range(0, h, step):
        draw.line([(0, y), (w, y)], fill=grid_col, width=1)

    # 中心轨道全息环与毛玻璃视窗
    cx, cy = w // 2, h // 2
    r_outer = int(min(w, h) * 0.30)
    draw.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), outline=(*c1, 120), width=2)
    r_inner = int(r_outer * 0.72)
    draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), outline=(*c3, 95), width=2)

    pad_x, pad_y = int(w * 0.10), int(h * 0.16)
    card_fill = (10, 18, 36, 168) if not is_light else (255, 255, 255, 205)
    card_border = (*c1, 135)
    draw.rounded_rectangle((pad_x, pad_y, w - pad_x, h - pad_y), radius=24, fill=card_fill, outline=card_border, width=2)

    font_paths = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
    ]
    fp = next((p for p in font_paths if Path(p).exists()), None)
    title_sz = max(32, min(w, h) // 13)
    sub_sz = max(18, title_sz // 2)
    f_title = ImageFont.truetype(fp, title_sz) if fp else ImageFont.load_default()
    f_sub = ImageFont.truetype(fp, sub_sz) if fp else ImageFont.load_default()

    # 提取提示词里的中文核心主题作为视觉标题
    zh_part = re.sub(r"[A-Za-z0-9_,.:;/-]{8,}", "", prompt).strip(" ，,。·|")
    headline = (zh_part or prompt)[:32]
    fg = (244, 250, 255, 255) if not is_light else (22, 24, 29, 255)
    sub_fg = (*c1, 230) if not is_light else (15, 118, 110, 230)

    draw.text((pad_x + 42, pad_y + 36), "TRENDOS · HOLOGRAPHIC VISUAL", font=f_sub, fill=sub_fg)
    # 自动按宽度折行绘制主标题
    max_chars = max(8, int((w - pad_x * 2 - 84) / (title_sz * 1.05)))
    lines = [headline[i:i + max_chars] for i in range(0, len(headline), max_chars)][:3]
    ty = cy - int(len(lines) * title_sz * 0.65)
    for ln in lines:
        draw.text((pad_x + 42, ty), ln, font=f_title, fill=fg)
        ty += int(title_sz * 1.38)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG", optimize=True)
    return _save_image_bytes(buf.getvalue(), ".png")


async def generate_image(prompt: str, ratio: str = "16:9", style: str = "holo", backend_id: int | None = None) -> dict:
    """统一生图入口：指定图片后端 -> 已配置图片后端自动容灾 -> 免 Key Flux 生图 -> 本地全息高清渲染兜底。"""
    raw_prompt = (prompt or "").strip()
    if not raw_prompt:
        raise ValueError("请输入画面描述或标题")
    style_suffix = IMAGE_STYLES.get(style, "")
    full_prompt = f"{raw_prompt}, {style_suffix}" if style_suffix else raw_prompt
    w, h, _ = RATIO_SIZES.get(ratio, RATIO_SIZES["16:9"])

    candidates: list[dict] = []
    if backend_id:
        one = db.one("SELECT * FROM ai_backends WHERE id=?", (int(backend_id),))
        if one:
            candidates.append(one)
    candidates.extend([b for b in get_ordered_backends("image") if not backend_id or b["id"] != int(backend_id)])

    errors: list[str] = []
    for b in candidates:
        try:
            media_url = await _gen_via_backend(b, full_prompt, ratio)
            db.exe(
                "INSERT INTO image_logs(prompt,style,ratio,url,backend_name,extra,created_at) VALUES(?,?,?,?,?,?,?)",
                (raw_prompt, style, ratio, media_url, b["name"], db.dumps({"model": b["model"]}), time.time()),
            )
            return {"ok": True, "url": media_url, "backend": b["name"], "model": b["model"], "ratio": ratio}
        except Exception as e:
            errors.append(f"{b['name']}: {e}")

    # 未配置图片后端或全部繁忙：先试免 Key Pollinations Flux（设紧凑超时防卡顿）
    try:
        seed = random.randint(1000, 999999)
        p_url = f"https://image.pollinations.ai/prompt/{quote(full_prompt[:360])}?width={w}&height={h}&seed={seed}&nologo=true&model=flux"
        kw: dict = {"timeout": 14.0, "trust_env": False, "follow_redirects": True}
        if config.active_proxy():
            kw["proxy"] = config.active_proxy()
        async with httpx.AsyncClient(**kw) as cl:
            r = await cl.get(p_url)
            if r.status_code == 200 and len(r.content) > 4096 and "image" in (r.headers.get("content-type") or ""):
                media_url = _save_image_bytes(r.content, ".jpg")
                db.exe(
                    "INSERT INTO image_logs(prompt,style,ratio,url,backend_name,extra,created_at) VALUES(?,?,?,?,?,?,?)",
                    (raw_prompt, style, ratio, media_url, "免Key Flux直出", db.dumps({"errors": errors}), time.time()),
                )
                return {"ok": True, "url": media_url, "backend": "免Key Flux直出", "model": "flux", "ratio": ratio}
    except Exception:
        pass

    # 100% 可靠离线全息渲染兜底
    media_url = _render_holo_cover_fallback(raw_prompt, ratio, style=style)
    via_name = "本地全息艺术引擎（可在「模型与设置」接入万相/CogView/硅基流动/号池解锁写实生图）"
    db.exe(
        "INSERT INTO image_logs(prompt,style,ratio,url,backend_name,extra,created_at) VALUES(?,?,?,?,?,?,?)",
        (raw_prompt, style, ratio, media_url, "本地全息封面引擎", db.dumps({"errors": errors}), time.time()),
    )
    return {"ok": True, "url": media_url, "backend": via_name, "model": "holo-canvas", "ratio": ratio}


# ---------------------------------------------------------------------------
# 3. Aa 模板中心（10 套高转化实战写作与多图视觉模板）
# ---------------------------------------------------------------------------
TEMPLATES: list[dict] = [
    {
        "id": "tpl_tool_review",
        "cat": "AI 与工具评测",
        "platform": "wechat",
        "badge": "公众号 10w+ 常青",
        "title": "神器深度实测：省下 80% 时间的保姆级拆解",
        "desc": "痛点开场 → 3 大核心惊艳点 → 真实上手步骤 → 优缺点客观对比，极高收藏转发率。",
        "vars": ["工具/项目名称", "解决的最大痛点", "实测耗时或效果数字"],
        "content": "# 实测 {工具/项目名称}：终于把我从「{解决的最大痛点}」里解放出来了（附保姆级配置）\n\n> 实测数据：{实测耗时或效果数字}。没有一句废话，直接看我跑通的一线工作流。\n\n## 01 为什么之前的方案都不够用？\n\n做内容/写代码最怕的不是慢，而是每天重复做机械动作。在试过市面上七八款同类方案后，我总结了三个最致命的卡点……\n\n## 02 {工具/项目名称} 最让我惊艳的 3 个细节\n\n1. **零门槛开箱即用**：不需要折腾复杂依赖……\n2. **直击痛点的核心能力**：针对「{解决的最大痛点}」做了专门优化……\n3. **实测效果对比**：直接达到了「{实测耗时或效果数字}」……\n\n## 03 三步抄作业上手指南\n\n第一步：准备环境与入口\n第二步：关键参数调优（避开这 1 个小坑）\n第三步：接入日常工作流闭环\n\n## 04 谁最适合立刻用起来？\n\n如果你每天也在被「{解决的最大痛点}」消耗精力，这套方案值得你花 10 分钟装上试试。",
    },
    {
        "id": "tpl_xhs_list",
        "cat": "小红书干货清单",
        "platform": "cards",
        "badge": "高收藏多图",
        "title": "小红书 5 图信息差清单（直通 1080×1440 多图生成）",
        "desc": "天然适配 5 张卡片拆页：大字痛点封面 + 3 页步骤拆解 + 1 页总结互动。",
        "vars": ["清单主题", "目标人群", "核心收益"],
        "content": "{目标人群}必存！{清单主题}，亲测{核心收益}\n\n01｜先搞懂底层逻辑：别再盲目堆时间\n很多人做不好{清单主题}，不是不够努力，而是第一步方向就反了。先抓高杠杆环节，才能实现{核心收益}。\n\n02｜实操动作一：建立最小可行模板\n把每次都要重复想的结构固定成检查清单，每次开工直接填空，省去 70% 启动阻力。\n\n03｜实操动作二：用真实数据代替自我感动\n每周复盘哪一类钩子收藏最高，果断砍掉低效动作，把精力集中在高反馈区。\n\n04｜一页总结：建议先收藏再照着做\n掌握这套{清单主题}打法，普通{目标人群}也能稳步拿到{核心收益}。评论区聊聊你卡在哪一步？",
    },
    {
        "id": "tpl_x_thread",
        "cat": "X 爆款观点推文",
        "platform": "x",
        "badge": "高转发锐评",
        "title": "X 反常识暴论 + 5 条干货拆解帖",
        "desc": "第一句打破认知惯性，中间列硬核事实与数字，结尾抛出高讨论度问题。",
        "vars": ["核心议题", "大众误区", "真相结论"],
        "content": "大多数人对「{核心议题}」有个昂贵的误解：以为靠「{大众误区}」就能赢。\n\n跑完过去 30 天的真实样本后，我发现真相恰恰相反——{真相结论}。\n\n拆解 3 个一线观察：\n1/ 门槛正在塌陷，稀缺的不再是生成速度，而是审美与筛选标准；\n2/ 把工具串成自动化闭环的人，产能是单点试用的 6 倍以上；\n3/ 越早沉淀自己的私有提示词与样本库，复利越恐怖。\n\n你觉得未来半年，「{核心议题}」最大的分水岭会是什么？",
    },
    {
        "id": "tpl_douyin_60s",
        "cat": "短视频口播脚本",
        "platform": "douyin",
        "badge": "黄金前 3 秒",
        "title": "抖音 / 视频号 60 秒高完播口播逐字稿",
        "desc": "自带镜头景别与气口停顿提示：前 3 秒悬念钩子 → 痛点放大 → 3 点交付 → 评论引导。",
        "vars": ["话题核心", "反差数字", "一句话金句"],
        "content": "【0-3秒 黄金钩子｜近景直视镜头】\n先别划走！关于{话题核心}，90% 的人白白多花了{反差数字}的冤枉路！\n\n【4-18秒 痛点共鸣｜切屏幕实录】\n你是不是也遇到过这种情况：明明收藏了一堆教程，真到自己上手还是无从下笔？\n\n【19-48秒 核心干货｜节奏加快】\n其实高手只做对了一件事：先把输入源筛干净，再用固定骨架一鱼多吃。记住这句话：{一句话金句}。\n\n【49-60秒 互动钩子｜回到人物】\n我已经把完整实操步骤整理好了，觉得有用的点个赞防走丢，评论区聊聊你的看法！",
    },
    {
        "id": "tpl_news_deep",
        "cat": "科技热点快评",
        "platform": "wechat",
        "badge": "追热点抢首发",
        "title": "重磅突发事件：30 分钟出深度商业解读稿",
        "desc": "适合模型发布、行业大新闻：发生了什么 → 为什么重要 → 对普通人的 3 个直接影响。",
        "vars": ["突发事件", "核心突破点", "对普通人的机会"],
        "content": "# 刚刚，{突发事件}！看懂「{核心突破点}」背后的 3 个新机会\n\n> 消息一出全网刷屏。剥离公关辞令，我们只看这次更新真正改变了什么。\n\n## 01 核心事实：到底更新了什么？\n\n用一句话概括这次「{突发事件}」最硬核的变化：{核心突破点}。\n\n## 02 行业震动：谁在受益，谁被替代？\n\n过去需要专业团队折腾数周的流程，现在被直接压缩到了分钟级……\n\n## 03 普通人现在就能抓住的机会\n\n重点盯住「{对普通人的机会}」这个切口，越早跑通工作流的人越吃红利。",
    },
    {
        "id": "tpl_indie_retro",
        "cat": "副业与独立开发",
        "platform": "wechat",
        "badge": "真实复盘吸粉",
        "title": "一人公司 / 副业月度真实复盘（数字流）",
        "desc": "真诚是必杀技：公开投入产出比、做对的 2 件事、踩过的 2 个坑与下月计划。",
        "vars": ["项目/赛道", "阶段成果", "最大踩坑教训"],
        "content": "# 复盘我的「{项目/赛道}」实践：拿到{阶段成果}后，我想坦白这几个踩坑真相\n\n## 01 先交底：真实投入与阶段结果\n\n这段时间围绕「{项目/赛道}」死磕，目前跑出的结果是：{阶段成果}。\n\n## 02 做对了哪两件事？\n\n1. **不追求大而全，先跑通最小闭环**；\n2. **坚持日更真实记录，让精准同频的人主动找过来**。\n\n## 03 最痛的一个教训：{最大踩坑教训}\n\n如果重来一次，我绝不会在早期花太多时间在表面装饰上，先把核心交付打透才是正道。",
    },
]


# ---------------------------------------------------------------------------
# 4. ❝ 提示词库（内置生图大师词 + 写作指令词，支持增删改查与收藏）
# ---------------------------------------------------------------------------
SEED_PROMPTS: list[dict] = [
    {
        "kind": "image",
        "category": "科技封面",
        "title": "VisionOS 全息玻璃 3D 科技头图",
        "preview_hint": "深空黑底 · 青紫棱镜折射 · Apple 发布会级质感",
        "content": "Futuristic spatial computing hero visual about {主题}, translucent frosted glass layers floating in deep obsidian space, cyan #00F0FF and violet #7C3AED volumetric rim light, precision micro-telemetry rings, Apple VisionOS aesthetic, Octane 8K render, clean negative space, no text",
        "starred": 1,
    },
    {
        "kind": "image",
        "category": "社论插画",
        "title": "《纽约客》极简商业社论插画",
        "preview_hint": "公众号深度长文首选 · 克制高级几何隐喻",
        "content": "Minimalist editorial conceptual illustration representing {主题}, inspired by The New Yorker and Monocle magazine, warm ivory paper texture, emerald green and terracotta accents, clever visual metaphor, balanced composition, vector print texture, no text",
        "starred": 1,
    },
    {
        "kind": "image",
        "category": "小红书实拍",
        "title": "晨光木桌博主实拍氛围感配图",
        "preview_hint": "自然窗光 · MacBook 与手冲咖啡 · 高点击种草感",
        "content": "Aesthetic overhead flatlay photography on a warm walnut desk showing workspace for {主题}, soft morning sunlight casting window blinds shadows, sleek silver laptop, ceramic pour-over coffee cup, indoor plant, Fujifilm Classic Chrome film look, 35mm f/1.8, no text",
        "starred": 1,
    },
    {
        "kind": "image",
        "category": "信息图场景",
        "title": "3D 等距微缩立体工坊（高点击封面）",
        "preview_hint": "精致粘土与磨砂亚克力质感 · 适合教程拆解",
        "content": "Cute yet sophisticated 3D isometric miniature workshop metaphor for {主题}, matte clay and glowing acrylic blocks, soft studio global illumination, clean pastel dark contrast background, Blender Cycles 8k, ultra crisp details, no text",
        "starred": 0,
    },
    {
        "kind": "image",
        "category": "人文意境",
        "title": "新中式宋韵留白水墨金箔意境",
        "preview_hint": "读书/哲思/认知类公众号头图 · 东方高级审美",
        "content": "Contemporary Neo-Chinese minimalist ink painting expressing {主题}, misty distant mountains, subtle kintsugi gold leaf accent, vast zen negative space on fine Xuan paper, serene gallery lighting, poetic atmosphere, no text",
        "starred": 0,
    },
    {
        "kind": "image",
        "category": "治愈手绘",
        "title": "吉卜力夏日晴空温暖故事插画",
        "preview_hint": "情感/个人成长/效率生活 · 温暖治愈风",
        "content": "Hand-painted anime background art inspired by Studio Ghibli depicting {主题}, lush sunlit clouds, warm breeze, cozy desk by an open window, nostalgic gouache watercolor brushwork, uplifting mood, no text",
        "starred": 0,
    },
    {
        "kind": "writing",
        "category": "爆款钩子",
        "title": "黄金前 3 秒：5 种反常识爆款开头生成器",
        "preview_hint": "输入任意平淡主题，直接产出 5 个让人停住手指的开头",
        "content": "请围绕主题「{主题}」，分别用以下 5 种高停留心理机制各写 1 个不超过 60 字的黄金开头（拒绝套话、直接给干货张力）：\n1. 反常识暴论（打破大众默认共识）\n2. 具体代价/踩坑数字（真实痛感）\n3. 强对比实验结果（前后效率差）\n4. 极简偷懒捷径（最小行动门槛）\n5. 悬念提问（引发评论区站队）",
        "starred": 1,
    },
    {
        "kind": "writing",
        "category": "深度去AI味",
        "title": "真人一线实战专栏口吻重构指令",
        "preview_hint": "消除翻译腔与排比套话 · 注入颗粒度细节",
        "content": "请把下面关于「{主题}」的内容重构成一位有 5 年一线实战经验的创作者手记：\n- 严禁出现「总而言之、综上所述、赋能、闭环、抓手、显而易见、首先其次最后」\n- 多用短句与自然转折，像跟聪明朋友当面聊干货\n- 保留所有硬核数字、工具名与步骤细节，删掉一切正确的废话。",
        "starred": 1,
    },
    {
        "kind": "writing",
        "category": "小红书爆文",
        "title": "小红书高赞高收藏「痛点-拆解-清单」公式",
        "preview_hint": "自带 Emoji 视觉锚点 + 5 个高搜索长尾标签",
        "content": "请把「{主题}」改写成一篇高收藏率的小红书干货笔记：\n1. 给 3 个备选爆款标题（含人群锚点 + 结果数字 + 情绪词，≤20字）\n2. 正文分段清晰，每段不超过 3 行，重点步骤用 📌/💡 标注\n3. 结尾附一句自然引导收藏或评论区互动的钩子 + 6 个精准话题标签。",
        "starred": 0,
    },
    {
        "kind": "writing",
        "category": "羊毛/工具种草",
        "title": "硬核羊毛与开源神器速报帖公式",
        "preview_hint": "3 秒讲清白嫖额度、核心亮点与上车路径",
        "content": "请为「{主题}」写一篇极客清爽风的工具/羊毛速报：\n- 第一行直接亮明：是什么 + 免费/性价比核心亮点\n- 中间用 3 条极简要点讲清：能干嘛、比同类强在哪、怎么最快上手\n- 语气客观克制不夸张，像技术社区高赞分享帖。",
        "starred": 0,
    },
]


def _ensure_seed_prompts() -> None:
    cnt = db.one("SELECT COUNT(*) n FROM prompts")["n"]
    if cnt > 0:
        return
    now = time.time()
    for i, p in enumerate(SEED_PROMPTS):
        db.exe(
            "INSERT INTO prompts(kind,title,category,content,preview_hint,starred,used_count,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (p["kind"], p["title"], p["category"], p["content"], p["preview_hint"], p["starred"], 0, now - i),
        )


# YooAI 官方 1:1 分类体系（图片 10 大类 + 视频 8 大类）
YOOAI_IMAGE_CATS: list[tuple[str, str]] = [
    ("portrait", "人像"),
    ("fashion-beauty", "时尚美妆"),
    ("product", "电商产品"),
    ("food-drink", "美食饮品"),
    ("nature", "风景自然"),
    ("city-architecture", "城市建筑"),
    ("anime-illustration", "动漫插画"),
    ("art", "艺术绘画"),
    ("graphic-design", "平面设计"),
    ("fantasy-genre", "幻想题材"),
]

YOOAI_VIDEO_CATS: list[tuple[str, str]] = [
    ("ads-marketing", "广告营销"),
    ("film", "影视短片"),
    ("social-vlog", "社媒Vlog"),
    ("animation", "动画"),
    ("vfx", "视觉特效"),
    ("scenery", "风光场景"),
    ("people-motion", "人物动作"),
    ("product-showcase", "产品展示"),
]

YOOAI_IMG_CAT_RULES: list[tuple[str, list[str]]] = [
    ("动漫插画", ["动漫", "二次元", "anime", "chibi", "原神", "芙宁娜", "雷电", "初音", "eva", "日系", "插画", "手办", "cos", "漫画", "赛璐璐", "吉卜力"]),
    ("时尚美妆", ["时尚", "穿搭", "美妆", "口红", "妆容", "高定", "礼服", "大片", "杂志", "fashion", "outfit", "preppy", "模特", "封面女郎"]),
    ("电商产品", ["电商", "产品", "商业", "香水", "手机", "耳机", "手表", "包装", "静物", "product", "studio", "家居", "极简"]),
    ("美食饮品", ["美食", "咖啡", "甜点", "饮品", "奶茶", "料理", "蛋糕", "水果", "餐厅", "food", "coffee", "drink"]),
    ("风景自然", ["风景", "自然", "森林", "海边", "雪山", "日落", "星空", "花海", "山川", "田园", "nature", "landscape"]),
    ("城市建筑", ["城市", "建筑", "街景", "街道", "室内", "建筑设计", "摩天楼", "古镇", "city", "architecture", "street"]),
    ("平面设计", ["海报", "poster", "排版", "logo", "品牌", "字体", "图标", "ui", "信息图", "卡片", "九宫格", "3x3", "三联", "拼贴", "壁纸", "wallpaper", "封面"]),
    ("艺术绘画", ["油画", "水墨", "版画", "敦煌", "壁画", "浮世绘", "水彩", "素描", "厚涂", "宋韵", "社论", "mural", "painting", "escher"]),
    ("幻想题材", ["赛博", "科幻", "奇幻", "神话", "机甲", "龙", "魔法", "超现实", "微缩", "外星", "全息", "fantasy", "surreal", "cyber"]),
    ("人像", ["人像", "portrait", "自拍", "selfie", "写真", "女孩", "少女", "女性", "男友", "女友", "ccd", "胶片", "特写", "雨夜", "镜子", "摄影", "肖像"]),
]

YOOAI_VID_CAT_RULES: list[tuple[str, list[str]]] = [
    ("广告营销", ["广告", "营销", "带货", "品牌", "电商", "口播", "促销", "ad", "commercial"]),
    ("社媒Vlog", ["vlog", "自拍", "日常", "打卡", "换装", "outfit", "探店", "旅行", "selfie"]),
    ("动画", ["动漫", "anime", "chibi", "二次元", "动画", "手绘", "原神", "芙宁娜", "雷电", "3d卡通"]),
    ("视觉特效", ["特效", "全息", "parallax", "视差", "魔法", "粒子", "爆炸", "赛博", "变形", "vfx", "holographic"]),
    ("风光场景", ["风景", "风光", "海边", "山川", "城市", "延时", "航拍", "自然", "scenery", "landscape"]),
    ("产品展示", ["产品", "微距", "展示", "开箱", "手机", "汽车", "手表", "美食", "product", "macro"]),
    ("人物动作", ["舞蹈", "奔跑", "打斗", "动作", "武术", "运动", "走秀", "dance", "motion", "action"]),
    ("影视短片", ["电影", "短片", "镜头", "运镜", "剧情", "故事", "特写", "film", "cinema"]),
]


def _classify_yooai(kind: str, title: str, text: str) -> str:
    blob = (title + " " + text).lower()
    rules = YOOAI_VID_CAT_RULES if kind == "video" else YOOAI_IMG_CAT_RULES
    for cname, kws in rules:
        if any(k in blob for k in kws):
            return cname
    return "影视短片" if kind == "video" else "人像"


def _extract_yooai_cases(html_text: str) -> list[dict]:
    """从 yooai.site Next.js RSC 载荷中稳健提取 cases 数组。"""
    import json as _json
    marker = '\\"cases\\":['
    idx = html_text.find(marker)
    unescaped = True
    if idx == -1:
        marker = '"cases":['
        idx = html_text.find(marker)
        unescaped = False
    if idx == -1:
        return []
    chunk = html_text[idx + len(marker) - 1: idx + 260000]
    if unescaped:
        # 还原 Next.js RSC 字符串转义
        chunk = chunk.replace('\\\\"', '\x00').replace('\\"', '"').replace('\x00', '\\"').replace('\\\\n', '\\n')
    try:
        arr, _ = _json.JSONDecoder().raw_decode(chunk)
        return arr if isinstance(arr, list) else []
    except Exception:
        # 兜底按对象逐条提取
        out = []
        for m in re.finditer(r'\{"id":"([a-z0-9]+)","slug":"([^"]+)","kind":"(image|video)","title":"([^"]+)","src":"([^"]+)"', chunk):
            out.append({"id": m.group(1), "slug": m.group(2), "kind": m.group(3), "title": m.group(4), "src": m.group(5)})
        return out


async def sync_yooai_prompts(per_img_cat: int = 45, per_vid_cat: int = 30) -> dict:
    """并发抓取全部 10 大图片分类 + 8 大视频分类最新公开提示词（直接按分类页精确归类，5 秒入库 500+ 条；正文按需秒级拉取缓存）。"""
    _ensure_seed_prompts()
    existing_ext = {
        r["ext_id"]: r["id"]
        for r in db.q("SELECT id, ext_id FROM prompts WHERE ext_id!='' AND ext_id IS NOT NULL")
    }

    kw: dict = {"timeout": 18.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()

    tasks_meta: list[tuple[str, str, str, int]] = []
    for slug, cname in YOOAI_IMAGE_CATS:
        tasks_meta.append((f"https://yooai.site/zh-hans/image/{slug}", "image", cname, per_img_cat))
    for slug, cname in YOOAI_VIDEO_CATS:
        tasks_meta.append((f"https://yooai.site/zh-hans/video/{slug}", "video", cname, per_vid_cat))

    added = 0
    updated_cat = 0
    sem = asyncio.Semaphore(6)

    async with httpx.AsyncClient(**kw) as cl:
        async def fetch_cat_page(url: str, kind: str, cname: str, lim: int):
            nonlocal added, updated_cat
            async with sem:
                try:
                    r = await cl.get(url)
                    if r.status_code != 200:
                        return
                    cases = _extract_yooai_cases(r.text)
                except Exception:
                    return
            now = time.time()
            picked = 0
            for c in cases:
                cid = str(c.get("id") or "")
                slug = str(c.get("slug") or "")
                if not cid or not slug:
                    continue
                if cid in existing_ext:
                    # 修正已入库条目的真实分类
                    db.exe("UPDATE prompts SET category=? WHERE id=?", (cname, existing_ext[cid]))
                    updated_cat += 1
                    picked += 1
                    if picked >= lim:
                        break
                    continue
                cover = str(c.get("src") or "")
                if not cover:
                    continue
                if cover.endswith(".webp") and ".w480." not in cover:
                    cover = cover[:-5] + ".w480.webp"
                title = (c.get("title") or slug)[:120]
                model = str(c.get("model") or c.get("modelSeo") or "")
                ratio = str(c.get("ratio") or "")
                likes = int(c.get("likes") or 0)
                detail_url = f"https://yooai.site/zh-hans/prompts/{slug}"
                nid = db.exe(
                    "INSERT INTO prompts(kind,title,category,content,preview_hint,starred,used_count,created_at,cover,model,ratio,source_url,ext_id,likes) "
                    "VALUES(?,?,?,?,?,0,0,?,?,?,?,?,?,?)",
                    (kind, title, cname, "", "", now - picked * 0.01, cover, model, ratio, detail_url, cid, likes),
                )
                existing_ext[cid] = nid
                added += 1
                picked += 1
                if picked >= lim:
                    break

        await asyncio.gather(*(fetch_cat_page(*t) for t in tasks_meta))

    # 同时合并抓取 丹青画廊 (https://aiartg.github.io/) 与 YouMind (https://youmind.com/zh-TW/prompts/image)
    added_ag = await _sync_aiartg(existing_ext)
    added_ym = await _sync_youmind(existing_ext)
    added += added_ag + added_ym

    total = db.one("SELECT COUNT(*) n FROM prompts")["n"]
    return {"ok": True, "added": added, "total": total, "msg": f"更新完成：新增 {added} 条提示词（当前共 {total} 条，覆盖全部 18 个分类）"}


async def _sync_aiartg(existing_ext: dict[str, int]) -> int:
    """抓取丹青画廊 (aiartg.github.io) 内嵌 WORKS 数组，自动映射到统一图片分类。"""
    kw: dict = {"timeout": 18.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()
    try:
        async with httpx.AsyncClient(**kw) as cl:
            r = await cl.get("https://aiartg.github.io/")
            if r.status_code != 200:
                return 0
            txt = r.text
    except Exception:
        return 0

    m = re.search(r"var\s+WORKS\s*=\s*\[(.*?)\];", txt, re.S)
    if not m:
        return 0
    raw_block = m.group(1)
    # 逐条提取 JS 对象字段（兼容非标准引号键名）
    objs = re.findall(r"\{[^{}]+\}", raw_block, re.S)
    cat_map = {
        "portrait": "人像",
        "landscape": "风景自然",
        "architecture": "城市建筑",
        "anime": "动漫插画",
        "art": "艺术绘画",
        "design": "平面设计",
        "fantasy": "幻想题材",
        "product": "电商产品",
        "food": "美食饮品",
        "fashion": "时尚美妆",
    }
    added = 0
    now = time.time()

    def _f(obj_s: str, key: str) -> str:
        mm = re.search(rf'\b{key}\s*:\s*"((?:[^"\\]|\\.)*)"', obj_s)
        if not mm:
            return ""
        return mm.group(1).replace('\\"', '"').replace("\\n", "\n").strip()

    for idx, o in enumerate(objs):
        src = _f(o, "src")
        title = _f(o, "title")
        if not src or not title:
            continue
        ext_id = "aiartg:" + hashlib.md5(src.encode()).hexdigest()[:12]
        if ext_id in existing_ext:
            continue
        cover = src if src.startswith("http") else f"https://aiartg.github.io/{src.lstrip('/')}"
        raw_cat = _f(o, "cat").lower()
        topic = _f(o, "topic")
        alt = _f(o, "alt")
        desc = _f(o, "desc")
        prompt_body = _f(o, "prompt") or alt or desc or title
        post = _f(o, "post") or "https://aiartg.github.io/"
        cname = cat_map.get(raw_cat) or _classify_yooai("image", title + " " + topic, prompt_body)
        nid = db.exe(
            "INSERT INTO prompts(kind,title,category,content,preview_hint,starred,used_count,created_at,cover,model,ratio,source_url,ext_id,likes) "
            "VALUES('image',?,?,?,?,0,0,?,?,?,?,?,?,0)",
            (title[:120], cname, prompt_body[:4000], (desc or topic)[:200], now - idx * 0.02, cover, "X · 丹青画廊", "", post, ext_id),
        )
        existing_ext[ext_id] = nid
        added += 1
    return added


YOUMIND_IMAGE_CATS: list[tuple[str, str]] = [
    ("portrait-selfie", "人像"),
    ("fashion-item", "时尚美妆"),
    ("ecommerce-main-image", "电商产品"),
    ("product-marketing", "电商产品"),
    ("food-drink", "美食饮品"),
    ("landscape-nature", "风景自然"),
    ("architecture-interior", "城市建筑"),
    ("cityscape-street", "城市建筑"),
    ("anime-manga", "动漫插画"),
    ("illustration", "动漫插画"),
    ("oil-painting", "艺术绘画"),
    ("ink-chinese-style", "艺术绘画"),
    ("poster-flyer", "平面设计"),
    ("infographic-edu-visual", "平面设计"),
    ("youtube-thumbnail", "平面设计"),
    ("cyberpunk-sci-fi", "幻想题材"),
    ("3d-render", "幻想题材"),
    ("cinematic-film-still", "人像"),
    ("retro-vintage", "艺术绘画"),
]


async def _sync_youmind(existing_ext: dict[str, int]) -> int:
    """并发抓取 YouMind 19 个精选图像分类页的 JSON-LD ItemList，补充高审美提示词与封面。"""
    kw: dict = {
        "timeout": 22.0,
        "trust_env": True,
        "follow_redirects": True,
        "headers": {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"},
    }
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()

    added = 0
    now = time.time()
    sem = asyncio.Semaphore(5)

    async with httpx.AsyncClient(**kw) as cl:
        async def fetch_one(slug: str, cname: str):
            nonlocal added
            url = f"https://youmind.com/zh-TW/prompts/image/{slug}"
            try:
                async with sem:
                    r = await cl.get(url)
                if r.status_code != 200:
                    return
                txt = r.text
            except Exception:
                return
            for m in re.finditer(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', txt, re.S):
                try:
                    data = json.loads(m.group(1))
                except Exception:
                    continue
                nodes = data.get("@graph") if isinstance(data, dict) and isinstance(data.get("@graph"), list) else [data]
                for node in nodes:
                    if not isinstance(node, dict):
                        continue
                    me = node.get("mainEntity") or {}
                    items = me.get("itemListElement") if isinstance(me, dict) else None
                    if not isinstance(items, list):
                        continue
                    for idx, it in enumerate(items):
                        if not isinstance(it, dict):
                            continue
                        purl = str(it.get("url") or "").strip()
                        title = str(it.get("name") or "").strip()
                        cover = str(it.get("image") or "").strip()
                        if not purl or not title or not cover:
                            continue
                        ext_id = "ym:" + hashlib.md5(purl.encode()).hexdigest()[:12]
                        if ext_id in existing_ext:
                            continue
                        nid = db.exe(
                            "INSERT INTO prompts(kind,title,category,content,preview_hint,starred,used_count,created_at,cover,model,ratio,source_url,ext_id,likes) "
                            "VALUES('image',?,?,?,'',0,0,?,?,?,?,?,?,0)",
                            (title[:120], cname, "", now - idx * 0.015, cover, "YouMind 精选", "", purl, ext_id),
                        )
                        existing_ext[ext_id] = nid
                        added += 1

        await asyncio.gather(*(fetch_one(s, c) for s, c in YOUMIND_IMAGE_CATS))
    return added


async def get_prompt_detail(pid: int) -> dict:
    """获取单条提示词详情；若正文尚未缓存且有来源链接，自动毫秒级拉取完整原文并永久入库缓存。"""
    import html as _html
    row = db.one("SELECT * FROM prompts WHERE id=?", (pid,))
    if not row:
        raise ValueError("提示词不存在")
    if len((row.get("content") or "").strip()) >= 20 or not row.get("source_url"):
        return row

    kw: dict = {"timeout": 18.0, "trust_env": True, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()
    prompt_txt = ""
    desc = ""
    try:
        async with httpx.AsyncClient(**kw) as cl:
            dr = await cl.get(row["source_url"])
            if dr.status_code == 200:
                txt = dr.text
                # 1) YooAI 格式
                m_pre = re.search(r"whitespace-pre-wrap[^>]*>([^<]{15,})", txt)
                if m_pre:
                    prompt_txt = _html.unescape(m_pre.group(1)).strip()
                # 2) YouMind 格式（textarea 提示詞框或 JSON-LD text）
                if not prompt_txt and "youmind.com" in (row.get("source_url") or ""):
                    m_ta = re.search(r'<textarea[^>]+aria-label="[^"]*提示[^"]*"[^>]*>(.*?)</textarea>', txt, re.S)
                    if m_ta:
                        prompt_txt = _html.unescape(m_ta.group(1)).strip()
                    if not prompt_txt:
                        for lm in re.finditer(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', txt, re.S):
                            try:
                                ld = json.loads(lm.group(1))
                                if isinstance(ld, dict) and isinstance(ld.get("text"), str) and len(ld["text"]) >= 20:
                                    prompt_txt = ld["text"].strip()
                                    break
                            except Exception:
                                pass
                m_desc = re.search(r'<meta[^>]+name="description"[^>]+content="([^"]+)"', txt)
                if m_desc:
                    desc = _html.unescape(m_desc.group(1)).strip()
    except Exception:
        pass
    final_txt = (prompt_txt or desc or row["title"])[:4000]
    db.exe("UPDATE prompts SET content=?, preview_hint=? WHERE id=?", (final_txt, desc[:220], pid))
    return db.one("SELECT * FROM prompts WHERE id=?", (pid,)) or row


def list_prompts(kind: str = "image", category: str = "", model: str = "", q: str = "") -> dict:
    _ensure_seed_prompts()
    # 图片/视频画廊按带图优先 + 最新排序（不再把纯文本写作词顶到图片瀑布流最上面）
    all_rows = db.q("SELECT * FROM prompts ORDER BY CASE WHEN cover!='' THEN 0 ELSE 1 END, starred DESC, id DESC")

    kind_counts = {
        "image": sum(1 for r in all_rows if r["kind"] == "image"),
        "video": sum(1 for r in all_rows if r["kind"] == "video"),
        "writing": sum(1 for r in all_rows if r["kind"] == "writing"),
        "all": len(all_rows),
    }
    rows = [r for r in all_rows if not kind or r["kind"] == kind]

    cat_map: dict[str, int] = {}
    mod_map: dict[str, int] = {}
    for r in rows:
        c = r.get("category") or "人像"
        cat_map[c] = cat_map.get(c, 0) + 1
        m = (r.get("model") or "").strip()
        if m:
            mod_map[m] = mod_map.get(m, 0) + 1

    # 严格按 YooAI 官方分类顺序呈现
    if kind == "image":
        categories = [{"slug": s, "name": n, "count": cat_map.get(n, 0)} for s, n in YOOAI_IMAGE_CATS]
    elif kind == "video":
        categories = [{"slug": s, "name": n, "count": cat_map.get(n, 0)} for s, n in YOOAI_VIDEO_CATS]
    else:
        categories = [{"slug": "", "name": k, "count": v} for k, v in sorted(cat_map.items(), key=lambda x: -x[1])]

    if category:
        rows = [r for r in rows if (r.get("category") or "") == category]
    if model:
        rows = [r for r in rows if (r.get("model") or "") == model]
    if q.strip():
        ql = q.strip().lower()
        rows = [r for r in rows if ql in (r["title"] + " " + r["content"] + " " + r["category"] + " " + (r.get("model") or "")).lower()]

    return {
        "items": rows,
        "kind_counts": kind_counts,
        "categories": categories,
        "models": [{"name": k, "count": v} for k, v in sorted(mod_map.items(), key=lambda x: -x[1])],
    }


# ---------------------------------------------------------------------------
# 5B. 🧩 Agent Skill 技能抓取雷达（直连 skills.sh 全球实时榜单）
# ---------------------------------------------------------------------------
SKILL_CAT_RULES: list[tuple[str, list[str]]] = [
    ("前端与设计", ["design", "ui", "ux", "frontend", "react", "next", "vue", "css", "tailwind", "figma", "mobile", "web", "canvas", "slide", "ppt", "theme"]),
    ("浏览器与自动化", ["browser", "playwright", "scrape", "crawl", "agent", "mcp", "cli", "automation", "workflow", "openclaw", "cron", "bot"]),
    ("视频与多媒体", ["video", "hyperframes", "remotion", "audio", "voice", "image", "photo", "render", "ffmpeg", "media", "youtube", "podcast"]),
    ("写作与营销", ["write", "copy", "seo", "blog", "content", "social", "marketing", "wechat", "xhs", "tweet", "prompt", "doc", "pdf", "markdown"]),
    ("效率与研究", ["find-skills", "search", "research", "memory", "obsidian", "notion", "plan", "brainstorm", "review", "summary", "calendar"]),
]


def _classify_skill(name: str, source: str) -> str:
    blob = (name + " " + source).lower()
    for cname, kws in SKILL_CAT_RULES:
        if any(k in blob for k in kws):
            return cname
    return "编程与架构"


async def sync_skills_sh(limit: int = 120) -> dict:
    """从 https://skills.sh/ 实时抓取全球热门 Agent Skills（含安装量、近8周趋势、官方标识与 npx 安装命令）。"""
    import json as _json
    kw: dict = {"timeout": 18.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()

    async with httpx.AsyncClient(**kw) as cl:
        r = await cl.get("https://skills.sh/")
        r.raise_for_status()
        txt = r.text

    marker = '\\"initialSkills\\":['
    idx = txt.find(marker)
    unesc = True
    if idx == -1:
        marker = '"initialSkills":['
        idx = txt.find(marker)
        unesc = False
    if idx == -1:
        raise RuntimeError("未在 skills.sh 页面解析到 initialSkills 数据")

    chunk = txt[idx + len(marker) - 1: idx + 450000]
    if unesc:
        chunk = chunk.replace('\\"', '"')
    arr, _ = _json.JSONDecoder().raw_decode(chunk)

    now = time.time()
    added = 0
    updated = 0
    for it in (arr or [])[:limit]:
        src = str(it.get("source") or "").strip()
        sid = str(it.get("skillId") or it.get("name") or "").strip()
        name = str(it.get("name") or sid).strip()
        if not src or not sid:
            continue
        installs = int(it.get("installs") or 0)
        wk_list = it.get("weeklyInstalls") if isinstance(it.get("weeklyInstalls"), list) else []
        wk_total = sum(int(x or 0) for x in wk_list[-2:])  # 近两周热度
        is_off = 1 if it.get("isOfficial") else 0
        cat = _classify_skill(name, src)
        cmd = f"npx skills add {src} --skill {sid}"
        url = f"https://skills.sh/{src}/{sid}"
        gh = f"https://github.com/{src}"
        ex = db.one("SELECT id FROM agent_skills WHERE source=? AND skill_id=?", (src, sid))
        wk_json = db.dumps([int(x or 0) for x in wk_list[-8:]])
        if ex:
            db.exe(
                "UPDATE agent_skills SET name=?, category=?, installs=?, weekly_total=?, weekly_series=?, is_official=?, install_cmd=?, url=?, github_url=?, updated_at=? WHERE id=?",
                (name, cat, installs, wk_total, wk_json, is_off, cmd, url, gh, now, ex["id"]),
            )
            updated += 1
        else:
            db.exe(
                "INSERT INTO agent_skills(skill_id,name,source,category,installs,weekly_total,weekly_series,is_official,install_cmd,url,github_url,starred,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,0,?)",
                (sid, name, src, cat, installs, wk_total, wk_json, is_off, cmd, url, gh, now),
            )
            added += 1

    total = db.one("SELECT COUNT(*) n FROM agent_skills")["n"]
    return {"ok": True, "added": added, "updated": updated, "total": total, "msg": f"skills.sh 同步完成：新增 {added} 个，更新 {updated} 个（共 {total} 个技能）"}


def list_skills(category: str = "", q: str = "", sort: str = "installs") -> dict:
    order = "starred DESC, weekly_total DESC, installs DESC" if sort == "weekly" else "starred DESC, installs DESC"
    all_rows = db.q(f"SELECT * FROM agent_skills ORDER BY {order} LIMIT 300")
    cat_map: dict[str, int] = {}
    for r in all_rows:
        c = r.get("category") or "编程与架构"
        cat_map[c] = cat_map.get(c, 0) + 1
    rows = all_rows
    if category:
        rows = [r for r in rows if (r.get("category") or "") == category]
    if q.strip():
        ql = q.strip().lower()
        rows = [r for r in rows if ql in (r["name"] + " " + r["source"] + " " + r["category"]).lower()]
    return {
        "total": len(all_rows),
        "items": rows,
        "categories": [{"name": k, "count": v} for k, v in sorted(cat_map.items(), key=lambda x: -x[1])],
    }


# ---------------------------------------------------------------------------
# 5. 📁 素材库聚合 & 🕒 全站创作记录时间轴
# ---------------------------------------------------------------------------
def list_all_media(kind_filter: str = "", q: str = "") -> list[dict]:
    """统一聚合 data/media（AI生图 + 粘贴上传 + 抓图）与 image_logs 提示词元数据。"""
    logs_by_url = {
        r["url"]: r
        for r in db.q("SELECT * FROM image_logs ORDER BY id DESC LIMIT 400")
    }
    out: list[dict] = []
    for f in sorted(config.MEDIA.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            continue
        url = f"/files/media/{f.name}"
        lg = logs_by_url.get(url)
        if lg:
            src_type = "ai"
            label = lg.get("prompt") or f.name
            sub = f"{lg.get('backend_name') or 'AI生图'} · {lg.get('ratio') or ''}"
        elif f.name.startswith("paste_") or f.name.startswith("up_"):
            src_type = "upload"
            label = f.name
            sub = "剪贴板 / 本地上传"
        else:
            src_type = "capture"
            label = f.name
            sub = "网页实拍 / 抓取配图"

        if kind_filter and kind_filter != src_type:
            continue
        if q.strip() and q.strip().lower() not in (label + " " + sub).lower():
            continue
        st = f.stat()
        out.append({
            "name": f.name,
            "url": url,
            "kind": src_type,
            "title": label[:80],
            "sub": sub,
            "size_kb": max(1, round(st.st_size / 1024)),
            "at": st.st_mtime,
        })
    return out[:180]


def list_creation_history(kind: str = "", q: str = "") -> list[dict]:
    """聚合全站 4 类历史创作产物：多平台文章、四轨爆款改写、AI 生图、神评抢位。"""
    timeline: list[dict] = []

    if not kind or kind == "article":
        for a in db.q("SELECT * FROM articles ORDER BY updated_at DESC LIMIT 80"):
            v = a.get("variants") or {}
            preview = v.get("wechat") or v.get("x") or v.get("xhs") or v.get("origin") or ""
            timeline.append({
                "type": "article",
                "type_label": "多平台文章",
                "id": a["id"],
                "title": a["title"],
                "summary": preview[:140],
                "copy_text": preview,
                "cover": a.get("cover") or "",
                "meta": f"{len([k for k, val in v.items() if val])} 个平台变体 · {a.get('status') or 'draft'}",
                "at": a.get("updated_at") or 0,
            })

    if not kind or kind == "rewrite":
        rws = db.q(
            "SELECT r.item_id, r.data, r.created_at, i.title, i.source_label "
            "FROM rewrites r LEFT JOIN items i ON i.id = r.item_id ORDER BY r.created_at DESC LIMIT 80"
        )
        for r in rws:
            d = r.get("data") or {}
            txt = d.get("xhs_body") or d.get("x_main") or d.get("douyin_script") or ""
            timeline.append({
                "type": "rewrite",
                "type_label": "四轨爆款改写",
                "id": r["item_id"],
                "title": (r.get("title") or d.get("xhs_title") or "四轨改写稿").replace("【", "[").replace("】", "]"),
                "summary": txt[:150],
                "copy_text": txt,
                "cover": "",
                "meta": f"来源：{r.get('source_label') or '热点导入'} · 含 X / 小红书 / 抖音 / 视频号",
                "at": r.get("created_at") or 0,
            })

    if not kind or kind == "image":
        for im in db.q("SELECT * FROM image_logs ORDER BY created_at DESC LIMIT 80"):
            timeline.append({
                "type": "image",
                "type_label": "AI 视觉生图",
                "id": im["id"],
                "title": im["prompt"][:64],
                "summary": f"画幅 {im.get('ratio')} · 风格 {im.get('style') or '默认'} · 引擎：{im.get('backend_name')}",
                "copy_text": im["prompt"],
                "cover": im["url"],
                "meta": f"{im.get('backend_name')} · {im.get('ratio')}",
                "at": im.get("created_at") or 0,
            })

    if not kind or kind == "comment":
        cms = db.q(
            "SELECT c.item_id, c.data, c.created_at, i.title "
            "FROM comments c LEFT JOIN items i ON i.id = c.item_id ORDER BY c.created_at DESC LIMIT 60"
        )
        for c in cms:
            arr = (c.get("data") or {}).get("comments") or []
            first = arr[0].get("text", "") if arr else ""
            timeline.append({
                "type": "comment",
                "type_label": "神评抢位",
                "id": c["item_id"],
                "title": c.get("title") or "推文神评候选",
                "summary": first[:140],
                "copy_text": "\n\n".join(f"[{x.get('style')}] {x.get('text')}" for x in arr),
                "cover": "",
                "meta": f"共 {len(arr)} 条高赞回复角度",
                "at": c.get("created_at") or 0,
            })

    timeline.sort(key=lambda x: float(x.get("at") or 0), reverse=True)
    if q.strip():
        ql = q.strip().lower()
        timeline = [x for x in timeline if ql in (x["title"] + " " + x["summary"] + " " + x["type_label"]).lower()]
    return timeline[:120]


# ---------------------------------------------------------------------------
# 6. 超爆选题中枢 (Super Topics) + 评论 AI 分析 + 超棒爆款/视频拆解
# ---------------------------------------------------------------------------
SUPER_CHANNELS: list[tuple[str, str]] = [
    ("all", "全部选题"),
    ("xhs", "小红书爆款选题"),
    ("github", "GitHub项目"),
    ("douyin", "抖音爆款"),
    ("bili", "清单与长视频"),
    ("aigc", "AIGC与科技"),
    ("zhihu", "知识大赏"),
    ("x", "X / 海外热帖"),
]

SUPER_TAGS: list[tuple[str, list[str]]] = [
    ("提示词", ["提示词", "prompt", "指令", "咒语", "模板"]),
    ("Skill与Agent", ["agent", "skill", "mcp", "智能体", "openclaw", "codex", "自动化", "bot"]),
    ("AI编程与应用", ["github", "开源", "代码", "编程", "python", "cursor", "claude", "gpt", "deepseek", "llm", "模型", "sdk", "cli"]),
    ("AI办公与工作流", ["办公", "效率", "工作流", "workflow", "ppt", "文档", "笔记", "神器", "工具", "自动化"]),
    ("AIGC视觉与短剧", ["生图", "视频", "短剧", "sora", "veo", "豆包", "即梦", "comfyui", "midjourney", "剪辑", "设计", "动画"]),
    ("商业与副业", ["副业", "变现", "赚钱", "电商", "选品", "创业", "商业", "流量", "涨粉", "独立开发"]),
]


def _match_super_channel(row: dict, ch: str) -> bool:
    if not ch or ch == "all":
        return True
    s = row.get("source") or ""
    if ch == "xhs":
        return s.startswith("xhs")
    if ch == "github":
        return s.startswith("github")
    if ch == "douyin":
        return s.startswith("douyin")
    if ch == "bili":
        return s.startswith("bili")
    if ch == "zhihu":
        return s.startswith("zhihu")
    if ch == "x":
        return s.startswith("x_") or str(row.get("id") or "").startswith("x:")
    if ch == "aigc":
        return s in ("rss", "hn_front", "show_hn", "producthunt") or row.get("category") == "AI / 工具"
    return True


def _match_super_tag(blob_low: str, tag: str) -> bool:
    if not tag:
        return True
    for name, kws in SUPER_TAGS:
        if name == tag:
            return any(k in blob_low for k in kws)
    return True


def query_super_topics(
    channel: str = "all",
    tag: str = "",
    q: str = "",
    days: int = 0,
    fmt: str = "",
    sort: str = "score",
    trash: int = 0,
    limit: int = 80,
) -> dict:
    """多渠道超爆选题统一检索：返回渠道真实计数、领域标签计数与带封面/互动指标的选题卡。"""
    now = time.time()
    if trash:
        all_rows = db.q("SELECT * FROM items WHERE status='ignored' ORDER BY published_at DESC LIMIT 300")
    else:
        all_rows = db.q("SELECT * FROM items WHERE status!='ignored' ORDER BY score DESC, published_at DESC LIMIT 3500")

    # 1) 各渠道计数（非垃圾篓态下基于全量有效库）
    ch_counts: list[dict] = []
    for ck, cl in SUPER_CHANNELS:
        cnt = sum(1 for r in all_rows if _match_super_channel(r, ck))
        ch_counts.append({"id": ck, "label": cl, "count": cnt})

    # 2) 按渠道切分后计算细分领域标签计数
    ch_rows = [r for r in all_rows if _match_super_channel(r, channel)]
    tag_counts: list[dict] = [{"name": "", "label": "全部素材", "count": len(ch_rows)}]
    blobs = [((r.get("title") or "") + " " + (r.get("content") or "")).lower() for r in ch_rows]
    for tname, kws in SUPER_TAGS:
        c = sum(1 for b in blobs if any(k in b for k in kws))
        tag_counts.append({"name": tname, "label": tname, "count": c})

    # 3) 二级标签 + 时间 + 形式 + 搜索词过滤
    filtered: list[dict] = []
    ql = q.strip().lower()
    cut = now - days * 86400 if days > 0 else 0
    for r, b in zip(ch_rows, blobs):
        if tag and not _match_super_tag(b, tag):
            continue
        if cut and float(r.get("published_at") or 0) < cut:
            continue
        if fmt == "video" and not (r.get("video") or (r.get("source") or "").startswith(("douyin", "bili"))):
            continue
        if fmt == "image" and not r.get("image"):
            continue
        if ql and ql not in b and ql not in (r.get("author") or "").lower():
            continue
        filtered.append(r)

    # 4) 排序：综合(score) / 点赞(likes) / 收藏(collects/stars) / 热度(heat) / 时间(new)
    def sort_key(it: dict):
        m = it.get("metrics") or {}
        if sort == "likes":
            return float(m.get("likes") or m.get("stars") or it.get("heat") or 0)
        if sort == "collects":
            return float(m.get("collects") or m.get("bookmarks") or m.get("rts") or m.get("stars") or it.get("score") or 0)
        if sort == "heat":
            return float(it.get("heat") or 0)
        if sort == "new":
            return float(it.get("published_at") or 0)
        # 综合：有实拍封面图小幅加权展示更美观 + 流量分 + 新鲜度
        has_img = 6 if (it.get("image") and "opengraph.githubassets" not in str(it.get("image"))) else 0
        return float(it.get("score") or 0) + has_img

    filtered.sort(key=sort_key, reverse=True)
    return {
        "total_all": len(all_rows),
        "matched": len(filtered),
        "channels": ch_counts,
        "tags": tag_counts,
        "trash_count": db.one("SELECT COUNT(*) n FROM items WHERE status='ignored'")["n"],
        "starred_count": db.one("SELECT COUNT(*) n FROM items WHERE status='starred'")["n"],
        "items": filtered[:limit],
    }


async def analyze_item_comments(item_id: str, force: bool = False) -> dict:
    from . import llm
    it = db.one("SELECT * FROM items WHERE id=?", (item_id,))
    if not it:
        raise ValueError("未找到该选题")
    ex = it.get("extra") if isinstance(it.get("extra"), dict) else {}
    if ex.get("comment_ai") and not force:
        return ex["comment_ai"]

    prompt = (
        f"请深度预判并拆解这条热门内容的评论区风向与变现机会：\n标题：{it['title']}\n来源：{it['source_label']}\n摘要：{(it.get('content') or '')[:400]}\n\n"
        "严格只输出 JSON：\n"
        "{\n"
        "  \"sentiment\": \"一句话概括受众核心情绪（如：强烈焦虑求方案 / 两极争议站队 / 伸手党求资源）\",\n"
        "  \"pain_points\": [\"评论区高频痛点1\", \"评论区高频痛点2\", \"评论区高频痛点3\"],\n"
        "  \"pinned_hooks\": [\"作者置顶引流/转化话术1\", \"作者置顶互动提问话术2\"],\n"
        "  \"follow_topic\": \"基于评论区未满足需求衍生出的下一篇必爆选题标题\"\n"
        "}"
    )
    res = None
    try:
        raw = await llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=0.72)
        res = llm.parse_json(raw)
    except Exception:
        pass
    if not isinstance(res, dict) or not res.get("pain_points"):
        clean = re.sub(r"^【[^】]+】", "", it["title"])[:26]
        res = {
            "sentiment": "高求知欲与实操焦虑并存，读者最期待直接能抄的懒人清单",
            "pain_points": [
                f"普通人零基础怎么最快上手「{clean}」而不踩坑？",
                "有没有免费平替或国内免折腾的替代方案？",
                "光看懂了原理，落地到日常工作流第一步该做什么？",
            ],
            "pinned_hooks": [
                f"把「{clean}」涉及的完整工具包和避坑清单整理好了，评论区扣【666】直接发你！",
                "你们实际用下来觉得最大的卡点是哪一步？抽 3 条走心评论下期专门拆解。",
            ],
            "follow_topic": f"实测完评论区呼声最高的 3 个方案，这才是搞定「{clean}」的最优解",
        }
    ex["comment_ai"] = res
    db.exe("UPDATE items SET extra=? WHERE id=?", (db.dumps(ex), item_id))
    return res


async def deconstruct_content(item_id: str = "", raw_input: str = "") -> dict:
    """超棒视频/爆文拆解：拆出前 3 秒钩子、分镜节奏、爆火心理基因、句式模板与 1:1 像素级仿写稿。"""
    from . import llm, reader
    title, body, url, platform = "", "", "", "全平台"
    if item_id:
        it = db.one("SELECT * FROM items WHERE id=?", (item_id,))
        if it:
            title = re.sub(r"^【[^】]+】", "", it.get("title") or "")
            body = it.get("content") or title
            url = it.get("url") or ""
            platform = it.get("source_label") or "热榜爆款"
    elif raw_input.strip():
        inp = raw_input.strip()
        if inp.startswith(("http://", "https://")):
            url = inp
            ext = await reader.fetch_clean_markdown(inp)
            title = ext.get("title") or inp[:60]
            body = ext.get("markdown") or title
            platform = "小红书" if "xiaohongshu" in inp else ("抖音" if "douyin" in inp else ("B站" if "bilibili" in inp else "网页/视频链接"))
        else:
            title = inp.splitlines()[0][:60]
            body = inp

    if not title:
        raise ValueError("请提供要拆解的选题或粘贴链接/文案")

    prompt = (
        f"你是百万粉短视频与爆文拆解专家。请对以下爆款内容做像素级结构拆解：\n"
        f"标题：{title}\n平台：{platform}\n内容摘要：{body[:1200]}\n\n"
        "严格只输出 JSON：\n"
        "{\n"
        "  \"hook_3s\": \"前3秒黄金钩子原理解析（它用什么反差/数字/痛点锁住了停留？）\",\n"
        "  \"viral_genes\": [\"爆火基因1（如：低门槛高确定性）\", \"爆火基因2\", \"爆火基因3\"],\n"
        "  \"segments\": [\n"
        "    {\"time\": \"00-03s\", \"stage\": \"黄金钩子\", \"action\": \"具体画面与台词设计\"},\n"
        "    {\"time\": \"04-18s\", \"stage\": \"痛点放大\", \"action\": \"具体冲突推进\"},\n"
        "    {\"time\": \"19-48s\", \"stage\": \"核心交付\", \"action\": \"信息增量与干货结构\"},\n"
        "    {\"time\": \"49-60s\", \"stage\": \"互动转化\", \"action\": \"引导点赞收藏评论的设计\"}\n"
        "  ],\n"
        "  \"skeleton\": \"可跨行业套用的万能填空句式骨架（含 {变量} 占位）\",\n"
        "  \"clone_script\": \"基于该结构 1:1 仿写的一篇全新高原创度口播/图文成稿（260字左右）\"\n"
        "}"
    )
    data = None
    try:
        raw = await llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=0.74)
        data = llm.parse_json(raw)
    except Exception:
        pass
    if not isinstance(data, dict) or not data.get("segments"):
        short = title[:24]
        data = {
            "hook_3s": f"开篇直接用「{short}」制造结果反差与认知缺口，不铺垫背景，第 1 秒即点名目标人群痛点。",
            "viral_genes": ["强结果导向（一眼看懂能省多少时间）", "结构模块化（高收藏价值）", "结尾低门槛互动钩子"],
            "segments": [
                {"time": "00-03s", "stage": "黄金钩子", "action": f"直视镜头抛出反常识结论：围绕「{short}」，90% 的人第一步就做反了"},
                {"time": "04-18s", "stage": "痛点共鸣", "action": "还原观众常见踩坑场景，拉满“这说的不就是我吗”的代入感"},
                {"time": "19-48s", "stage": "三步交付", "action": "按 1-2-3 编号给出极简实操动作，每步配一张实测对比画面"},
                {"time": "49-60s", "stage": "收藏引导", "action": "总结成一句话口诀，提醒先收藏防走丢并抛出二选一评论问题"},
            ],
            "skeleton": "别再靠{旧办法}死磕{痛点场景}了！我花{时间成本}实测出这套 3 步闭环：先{动作1}，再{动作2}，最后{动作3}，效率直接提升{结果数字}。",
            "clone_script": f"先别划走！如果你最近也在研究「{short}」，千万别一上来就盲目堆工具。\n\n我实测对比了十几种打法后发现，真正能稳定出结果的其实就三步：第一步，先把核心痛点收敛到每天最耗时的那一个环节；第二步，用现成骨架把输出流程固定下来；第三步，看真实完播和收藏反馈快速微调。\n\n建议先点个收藏慢慢照着做，你现在卡在哪一步？评论区聊聊！",
        }

    did = db.exe(
        "INSERT INTO deconstructions(item_id,title,url,platform,data,created_at) VALUES(?,?,?,?,?,?)",
        (item_id, title[:140], url, platform, db.dumps(data), time.time()),
    )
    return {"id": did, "item_id": item_id, "title": title, "url": url, "platform": platform, "data": data, "created_at": time.time()}


def list_deconstructions() -> list[dict]:
    return db.q("SELECT * FROM deconstructions ORDER BY id DESC LIMIT 50")



# ------------------------------------------------------------------ 🏷️ 自媒体流量标签与官方活动 (BetterOPC 实时同步)
async def sync_traffic_tags() -> dict:
    """实时抓取 betteropc.com/self-media/traffic-tags 的小红书/抖音/豆包官方流量标签与创作扶持活动。"""
    from bs4 import BeautifulSoup

    url = "https://betteropc.com/self-media/traffic-tags"
    kw: dict = {"timeout": 20.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()

    async with httpx.AsyncClient(**kw) as cl:
        r = await cl.get(url)
        r.raise_for_status()
        html_txt = r.text

    soup = BeautifulSoup(html_txt, "html.parser")
    items: list[dict] = []
    seen: set[str] = set()
    for a in soup.select('a[href^="/self-media/traffic-tags/"]'):
        href = a.get("href", "")
        if not href or href in seen:
            continue
        seen.add(href)
        title = a.get_text(" ", strip=True)
        if not title:
            continue
        card = a
        for _ in range(4):
            if card.parent:
                card = card.parent
        parts = [p.strip() for p in card.get_text("\n", strip=True).split("\n") if p.strip()]
        tags = [p for p in parts if p.startswith("#") and len(p) > 1]
        # 识别平台
        plat = "综合"
        for p_name in ("小红书", "抖音", "豆包", "视频号", "公众号", "B站", "快手"):
            if p_name in parts or p_name in title:
                plat = p_name
                break
        # 识别状态
        status = "长期有效"
        for st_name in ("长期有效", "进行中", "激励期", "征稿中", "已结束"):
            if st_name in parts:
                status = st_name
                break
        if "已结束" in " ".join(parts):
            status = "已结束"
        # 提取更新时间与描述
        updated = ""
        desc_candidates = []
        skip_set = {title, plat, status, "复制标签", "更新于", "999+", "AI 工具"} | set(tags)
        for idx, p in enumerate(parts):
            if p == "更新于" and idx + 1 < len(parts):
                updated = parts[idx + 1]
                continue
            if p == updated or p in skip_set or p.startswith("#"):
                continue
            if len(p) >= 8:
                desc_candidates.append(p)
        desc = " ".join(desc_candidates)[:260]
        items.append({
            "id": href.rsplit("/", 1)[-1],
            "title": title,
            "platform": plat,
            "status": status,
            "tags": tags,
            "desc": desc,
            "updated": updated,
            "url": f"https://betteropc.com{href}",
        })

    if items:
        db.kv_set("traffic_tags_cache", {"items": items, "synced_at": time.time()})
    return {"ok": True, "count": len(items), "items": items}


def list_traffic_tags(platform: str = "", status: str = "", q: str = "") -> dict:
    cached = db.kv_get("traffic_tags_cache") or {}
    all_items = cached.get("items") or []
    plat_counts: dict[str, int] = {}
    for x in all_items:
        p = x.get("platform") or "综合"
        plat_counts[p] = plat_counts.get(p, 0) + 1
    rows = list(all_items)
    if platform:
        rows = [x for x in rows if x.get("platform") == platform]
    if status == "active":
        rows = [x for x in rows if x.get("status") != "已结束"]
    elif status == "ended":
        rows = [x for x in rows if x.get("status") == "已结束"]
    if q.strip():
        ql = q.strip().lower()
        rows = [
            x for x in rows
            if ql in (x.get("title") or "").lower()
            or ql in (x.get("desc") or "").lower()
            or any(ql in t.lower() for t in (x.get("tags") or []))
        ]
    return {
        "total": len(all_items),
        "active_count": sum(1 for x in all_items if x.get("status") != "已结束"),
        "synced_at": cached.get("synced_at") or 0,
        "platforms": [{"name": k, "count": v} for k, v in sorted(plat_counts.items(), key=lambda kv: -kv[1])],
        "items": rows,
    }


# ------------------------------------------------------------------ ✈️ TGbox Telegram 频道/群组/机器人专栏
async def sync_tgbox() -> dict:
    """实时抓取 tgbox.cc 的热门 Telegram 频道、群组与实用机器人，持久化到本地缓存。"""
    from bs4 import BeautifulSoup

    pages = [
        ("频道", "https://tgbox.cc/channel/"),
        ("群组", "https://tgbox.cc/group/"),
        ("机器人", "https://tgbox.cc/bot/"),
    ]
    kw: dict = {"timeout": 20.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()

    items: list[dict] = []
    seen: set[str] = set()
    async with httpx.AsyncClient(**kw) as cl:
        for kind, url in pages:
            try:
                r = await cl.get(url)
                if r.status_code != 200:
                    continue
                soup = BeautifulSoup(r.text, "html.parser")
                for art in soup.select("article[data-entry-card]"):
                    handle = (art.get("data-entry-card") or "").strip()
                    if not handle or handle in seen:
                        continue
                    seen.add(handle)
                    a = art.select_one("h3 a")
                    title = a.get_text(" ", strip=True) if a else handle
                    href = a.get("href", f"/detail/{handle}/") if a else f"/detail/{handle}/"
                    img_el = art.select_one("img[src]")
                    avatar = img_el.get("src", "") if img_el else ""
                    p_el = art.select_one("p")
                    desc = p_el.get_text(" ", strip=True)[:220] if p_el else ""
                    # 尝试提取成员数与分类标签
                    full_txt = art.get_text(" ", strip=True)
                    m_mem = re.search(r"(\d+(?:\.\d+)?\s*[万千KkMm]|\d{3,})", full_txt)
                    members = m_mem.group(1) if m_mem else ""
                    cat_links = [
                        c.get_text(" ", strip=True)
                        for c in art.select("a[href]")
                        if c is not a and 1 < len(c.get_text(" ", strip=True)) <= 12
                    ]
                    items.append({
                        "id": handle,
                        "handle": handle,
                        "kind": kind,
                        "title": title[:100],
                        "desc": desc,
                        "avatar": avatar,
                        "members": members,
                        "tags": cat_links[:3],
                        "tg_url": f"https://t.me/{handle}",
                        "detail_url": f"https://tgbox.cc{href}" if href.startswith("/") else href,
                    })
            except Exception:
                continue

    if items:
        db.kv_set("tgbox_cache", {"items": items, "synced_at": time.time()})
    return {"ok": True, "count": len(items), "items": items}


def list_tgbox(kind: str = "", q: str = "") -> dict:
    cached = db.kv_get("tgbox_cache") or {}
    all_items = cached.get("items") or []
    kind_counts = {
        "频道": sum(1 for x in all_items if x.get("kind") == "频道"),
        "群组": sum(1 for x in all_items if x.get("kind") == "群组"),
        "机器人": sum(1 for x in all_items if x.get("kind") == "机器人"),
    }
    rows = list(all_items)
    if kind:
        rows = [x for x in rows if x.get("kind") == kind]
    if q.strip():
        ql = q.strip().lower()
        rows = [
            x for x in rows
            if ql in (x.get("title") or "").lower()
            or ql in (x.get("handle") or "").lower()
            or ql in (x.get("desc") or "").lower()
            or any(ql in t.lower() for t in (x.get("tags") or []))
        ]
    return {
        "total": len(all_items),
        "kind_counts": kind_counts,
        "synced_at": cached.get("synced_at") or 0,
        "items": rows,
    }


# ------------------------------------------------------------------ 🎬 Muse 视频与提示词专栏（内置精选 + 持续抓取更新 + X 链接直收）
def _load_muse_all() -> tuple[list[dict], set[str], float]:
    base_path = config.DATA / "muse_videos.json"
    base_items: list[dict] = []
    if base_path.exists():
        try:
            base_items = json.loads(base_path.read_text("utf-8"))
        except Exception:
            base_items = []
    extra_cache = db.kv_get("muse_extra_cache") or {}
    extra_items: list[dict] = extra_cache.get("items") or []
    synced_at: float = float(extra_cache.get("synced_at") or 0)
    starred: set[str] = set(db.kv_get("muse_starred_ids") or [])

    seen: set[str] = set()
    merged: list[dict] = []
    # 新抓取/用户手动导入的排在前面，内置 21 条高赞案例紧随其后
    for it in extra_items + base_items:
        mid = str(it.get("id") or it.get("url") or "")
        if not mid or mid in seen:
            continue
        seen.add(mid)
        row = dict(it)
        row["id"] = mid
        row["starred"] = mid in starred
        merged.append(row)
    return merged, starred, synced_at


def list_muse(group: str = "", category: str = "", q: str = "", sort: str = "default") -> dict:
    items, starred, synced_at = _load_muse_all()
    counts = {
        "all": len(items),
        "recent": sum(1 for x in items if x.get("group") == "recent"),
        "history": sum(1 for x in items if x.get("group") == "history"),
        "synced": sum(1 for x in items if x.get("group") == "synced"),
        "starred": sum(1 for x in items if x.get("starred")),
        "with_video": sum(1 for x in items if (x.get("clips") or [])),
    }
    cat_map: dict[str, int] = {}
    for x in items:
        c = (x.get("category") or "").strip()
        if c:
            cat_map[c] = cat_map.get(c, 0) + 1
    rows = list(items)
    if group == "starred":
        rows = [x for x in rows if x.get("starred")]
    elif group == "video":
        rows = [x for x in rows if (x.get("clips") or [])]
    elif group:
        rows = [x for x in rows if x.get("group") == group]
    if category:
        rows = [x for x in rows if (x.get("category") or "") == category]
    if q.strip():
        ql = q.strip().lower()
        rows = [
            x for x in rows
            if ql in (x.get("title") or "").lower()
            or ql in (x.get("author") or "").lower()
            or ql in (x.get("category") or "").lower()
            or ql in (x.get("summary") or "").lower()
            or any(ql in (pr.get("text") or "").lower() for pr in (x.get("prompts") or []))
        ]
    if sort == "likes":
        rows.sort(key=lambda x: -(int(x.get("likes") or 0)))
    elif sort == "bookmarks":
        rows.sort(key=lambda x: -(int(x.get("bookmarks") or 0)))
    elif sort == "date":
        rows.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return {
        "total": len(items),
        "counts": counts,
        "categories": [{"name": k, "count": v} for k, v in sorted(cat_map.items(), key=lambda kv: -kv[1])],
        "synced_at": synced_at,
        "items": rows,
    }


def toggle_muse_star(mid: str) -> dict:
    starred = set(db.kv_get("muse_starred_ids") or [])
    if mid in starred:
        starred.remove(mid)
        now_st = False
    else:
        starred.add(mid)
        now_st = True
    db.kv_set("muse_starred_ids", list(starred))
    return {"ok": True, "starred": now_st}


async def _hydrate_x_muse_tweet(cl: httpx.AsyncClient, tweet_url: str, fallback_title: str = "", fallback_desc: str = "") -> dict | None:
    """通过公开 fxtwitter API 拉取任意 X/Twitter Muse 视频推文的 MP4 直链、封面、正文提示词与点赞数。"""
    m = re.search(r"(?:x\.com|twitter\.com)/([^/\s]+)/status/(\d+)", tweet_url)
    if not m:
        return None
    user, tid = m.group(1), m.group(2)
    try:
        r = await cl.get(f"https://api.fxtwitter.com/{user}/status/{tid}")
        if r.status_code != 200:
            return None
        tw = (r.json() or {}).get("tweet") or {}
    except Exception:
        return None
    if not tw:
        return None

    media = tw.get("media") or {}
    clips: list[dict] = []
    for v in (media.get("videos") or []):
        vurl = v.get("url") or ""
        if not vurl:
            continue
        clips.append({
            "id": str(v.get("id") or tid),
            "poster": v.get("thumbnail_url") or "",
            "w": int(v.get("width") or 720),
            "h": int(v.get("height") or 1280),
            "duration": float(v.get("duration") or 0),
            "formats": [{"url": vurl, "w": int(v.get("width") or 720), "h": int(v.get("height") or 1280), "bitrate": 0}],
        })
    photos = media.get("photos") or []
    poster = (clips[0]["poster"] if clips else "") or (photos[0].get("url", "") if photos else "")
    text = (tw.get("text") or "").strip()
    author_obj = tw.get("author") or {}
    screen_name = author_obj.get("screen_name") or user
    created_at = str(tw.get("created_at") or "")[:10]
    title = (fallback_title or text.split("\n")[0] or f"Muse 案例 @{screen_name}").strip()[:60]
    return {
        "id": tid,
        "group": "synced",
        "rank": 0,
        "title": title,
        "author": f"@{screen_name}",
        "date": created_at,
        "likes": int(tw.get("likes") or 0),
        "bookmarks": int(tw.get("bookmarks") or 0),
        "url": f"https://x.com/{screen_name}/status/{tid}",
        "kind": "自动抓取 · 视频案例" if clips else "自动抓取 · 图文案例",
        "summary": (fallback_desc or text)[:160],
        "notes": [],
        "prompts": [{"label": "推文原文 / 提示词", "url": f"https://x.com/{screen_name}/status/{tid}", "text": text or fallback_desc}],
        "clips": clips,
        "poster": poster,
    }


async def import_muse_url(url: str) -> dict:
    """手动粘贴任意 X/Twitter Muse 推文链接，立即拉取视频与提示词收入 Muse 专栏。"""
    kw: dict = {"timeout": 15.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()
    async with httpx.AsyncClient(**kw) as cl:
        item = await _hydrate_x_muse_tweet(cl, url)
    if not item:
        raise ValueError("未能解析该 X 推文链接，请确认链接格式为 https://x.com/用户名/status/推文ID")
    cache = db.kv_get("muse_extra_cache") or {}
    extra: list[dict] = [x for x in (cache.get("items") or []) if str(x.get("id")) != item["id"]]
    extra.insert(0, item)
    db.kv_set("muse_extra_cache", {"items": extra, "synced_at": time.time()})
    return {"ok": True, "item": item}


async def sync_muse_cases() -> dict:
    """持续抓取更新 Muse 专栏：同步 apimodels/muse-video-prompts (205+ 条带成片视频与全文提示词) + 本地 Muse X 推文。"""
    existing, _, _ = _load_muse_all()
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    for x in existing:
        if x.get("id"):
            seen_ids.add(str(x["id"]))
        if x.get("url"):
            seen_urls.add(str(x["url"]).split("?")[0].rstrip("/"))
    cache = db.kv_get("muse_extra_cache") or {}
    extra: list[dict] = list(cache.get("items") or [])
    added = 0

    kw: dict = {"timeout": 22.0, "trust_env": False, "follow_redirects": True, "headers": {"User-Agent": config.UA}}
    if config.active_proxy():
        kw["proxy"] = config.active_proxy()

    async with httpx.AsyncClient(**kw) as cl:
        # 1) 核心持续更新源：apimodels/muse-video-prompts/main/data/prompts.json（205+ 条逐字提示词 + MP4 视频）
        try:
            r = await cl.get("https://raw.githubusercontent.com/apimodels/muse-video-prompts/main/data/prompts.json")
            if r.status_code == 200:
                arr = r.json()
                if isinstance(arr, list):
                    for row in arr:
                        if not isinstance(row, dict):
                            continue
                        purl = str(row.get("url") or "").split("?")[0].rstrip("/")
                        m_tid = re.search(r"/status/(\d+)", purl)
                        tid = m_tid.group(1) if m_tid else str(row.get("id") or "")
                        if not tid or tid in seen_ids or (purl and purl in seen_urls):
                            continue
                        seen_ids.add(tid)
                        if purl:
                            seen_urls.add(purl)
                        vurl = str(row.get("video_url") or "").strip()
                        poster = str(row.get("poster_url") or "").strip()
                        clips = []
                        if vurl:
                            clips.append({
                                "id": tid,
                                "poster": poster,
                                "w": 720,
                                "h": 1280,
                                "duration": float(row.get("seconds") or 0),
                                "formats": [{"url": vurl, "w": 720, "h": 1280, "bitrate": 0}],
                            })
                        cat_zh = str(row.get("category_zh") or row.get("category_en") or "Muse 视频").strip()
                        title = str(row.get("title_zh") or row.get("title_en") or tid).strip()
                        txt = str(row.get("text") or "").strip()
                        notes = []
                        if row.get("aspect"):
                            notes.append(f"画幅 {row['aspect']}")
                        if row.get("seconds"):
                            notes.append(f"时长 {row['seconds']}s")
                        if row.get("needs_reference"):
                            notes.append("需参考图")
                        if row.get("usage_note"):
                            notes.append(str(row["usage_note"])[:80])
                        extra.append({
                            "id": tid,
                            "group": "synced",
                            "category": cat_zh,
                            "rank": 0,
                            "title": title[:80],
                            "author": str(row.get("author") or ""),
                            "date": str(row.get("date") or ""),
                            "likes": 0,
                            "bookmarks": 0,
                            "url": purl,
                            "kind": cat_zh,
                            "summary": (str(row.get("usage_note") or "") or txt)[:140],
                            "notes": notes,
                            "prompts": [{"label": "提示词全文", "url": purl, "text": txt}],
                            "clips": clips,
                            "poster": poster,
                        })
                        added += 1
        except Exception:
            pass

    db.kv_set("muse_extra_cache", {"items": extra, "synced_at": time.time()})
    total = len(_load_muse_all()[0])
    return {"ok": True, "added": added, "total": total, "msg": f"Muse 专栏同步完成：新增 {added} 条视频提示词（当前共 {total} 条）"}
