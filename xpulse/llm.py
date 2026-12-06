"""OpenAI-compatible chat client.

未填 API Key 时自动走免 Key 通道（Pollinations，串行防 429 + 自动重试），保证 AI 改写/神评/翻译/选品文案全部真 AI 开箱即用；
填了 DeepSeek / Gemini / OpenAI / Ollama 等 Key 后自动切换为你自己的模型并发加速。
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil

import httpx

from . import config

FREE_URL = "https://text.pollinations.ai/openai"
FREE_MODEL = "openai"
_free_lock = asyncio.Lock()


def local_cli_agent() -> tuple[str, str] | None:
    """检测本机已登录的 Codex CLI（绝不走 claude）。"""
    p = shutil.which("codex")
    if p:
        return "codex", p
    return None


def has_key() -> bool:
    from . import creator_hub
    if creator_hub.get_ordered_backends("text"):
        return True
    c = config.get()["llm"]
    return bool(c.get("api_key") and c.get("base_url"))


def configured() -> bool:
    return has_key() or (local_cli_agent() is not None) or config.get()["llm"].get("free_fallback", True)


def label() -> str:
    from . import creator_hub
    pool = creator_hub.get_ordered_backends("text")
    if pool:
        b = pool[0]
        return f"{b['name']} · {b['model']}"[:22]
    c = config.get()["llm"]
    if c.get("api_key") and c.get("base_url"):
        return c["model"]
    cli = local_cli_agent()
    if cli:
        return "本机 Codex"
    return "内置免费AI"


def persona_block() -> str:
    """将用户配置的「我的账号人设卡」拼成系统指令，自动注入全站所有 AI 写作。"""
    p = config.get().get("persona") or {}
    lines = []
    if p.get("name"):
        lines.append(f"- 账号/IP 身份：{p['name']}")
    if p.get("positioning"):
        lines.append(f"- 账号定位：{p['positioning']}")
    if p.get("audience"):
        lines.append(f"- 目标读者：{p['audience']}")
    if p.get("tone"):
        lines.append(f"- 语言风格：{p['tone']}")
    if p.get("banned_words"):
        lines.append(f"- 严格禁用词：{p['banned_words']}")
    if p.get("cta_hook"):
        lines.append(f"- 结尾常用互动/引流钩子：{p['cta_hook']}")
    if not lines:
        return ""
    return "【创作者专属人设记忆（必须严格遵守）】\n" + "\n".join(lines) + "\n\n"


async def _run_local_cli(messages: list[dict], json_mode: bool = True) -> str | None:
    cli = local_cli_agent()
    if not cli:
        return None
    name, exe = cli
    parts = []
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            content = "\n".join(p.get("text", "") for p in content if p.get("type") == "text")
        parts.append(f"[{m.get('role', 'user')}]\n{content}")
    if json_mode:
        parts.append("\n请严格只输出合法 JSON 对象，不要包含任何解释文字。")
    prompt = "\n\n".join(parts)

    env = dict(os.environ)
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        env.pop(k, None)
    px = config.active_proxy()
    if px:
        env["HTTPS_PROXY"] = px
        env["HTTP_PROXY"] = px

    import tempfile
    tmp = tempfile.NamedTemporaryFile(prefix="trendos_codex_", suffix=".txt", delete=False)
    tmp_path = tmp.name
    tmp.close()
    cmd = [exe, "exec", "--skip-git-repo-check", "-c", "mcp_servers={}", "-o", tmp_path, prompt]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=env,
        )
        await asyncio.wait_for(proc.communicate(), timeout=75)
        if os.path.exists(tmp_path):
            txt = open(tmp_path, encoding="utf-8", errors="ignore").read().strip()
            if txt:
                return txt
    except Exception:
        pass
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass
    return None


def _proxy_for(url: str) -> str | None:
    """海外模型接口（Meta Muse / Gemini / OpenRouter / OpenAI）自动复用已配置的局部代理，国内模型直连。"""
    p = config.active_proxy()
    if not p:
        return None
    low = url.lower()
    if any(h in low for h in ("meta.ai", "openrouter.ai", "googleapis.com", "openai.com", "anthropic.com", "groq.com")):
        return p
    return None


async def _post_once(url: str, body: dict, headers: dict) -> str:
    kw: dict = {"timeout": 90, "trust_env": False}
    px = _proxy_for(url)
    if px:
        kw["proxy"] = px
    async with httpx.AsyncClient(**kw) as cl:
        for attempt in range(3):
            r = await cl.post(url, json=body, headers=headers)
            if r.status_code == 400 and "response_format" in body:
                body = {k: v for k, v in body.items() if k != "response_format"}
                r = await cl.post(url, json=body, headers=headers)
            if r.status_code in (429, 502, 503, 504) and attempt < 2:
                await asyncio.sleep(6.0 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
    raise RuntimeError("AI 请求繁忙，请稍后重试")


async def chat(messages: list[dict], json_mode: bool = True, vision: bool = False, temperature: float | None = None) -> str:
    from . import creator_hub
    c = config.get()["llm"]
    temp = temperature if temperature is not None else c["temperature"]
    pb = persona_block()
    if pb and messages and not any("只输出严格 JSON" in str(m.get("content", "")) for m in messages):
        messages = [{"role": "system", "content": pb}, *messages]

    # 1) 多文字后端号池优先（按激活态与优先级自动故障轮询 Failover）
    pool = creator_hub.get_ordered_backends("text")
    for b in pool:
        try:
            url = b["base_url"].rstrip("/") + "/chat/completions"
            vis_m = (b.get("extra") or {}).get("vision_model") or ""
            model = (vis_m or b["model"]) if vision else b["model"]
            headers = {"Authorization": f"Bearer {b['api_key']}"} if (b.get("api_key") or "").strip() else {}
            body = {"model": model, "messages": messages, "temperature": temp}
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            return await _post_once(url, body, headers)
        except Exception:
            continue

    if c.get("api_key") and c.get("base_url"):
        try:
            url = c["base_url"].rstrip("/") + "/chat/completions"
            model = (c.get("vision_model") or c["model"]) if vision else c["model"]
            headers = {"Authorization": f"Bearer {c['api_key']}"}
            body = {"model": model, "messages": messages, "temperature": temp}
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            return await _post_once(url, body, headers)
        except Exception:
            if not local_cli_agent() and not c.get("free_fallback", True):
                raise

    if not c.get("free_fallback", True) and not local_cli_agent():
        raise RuntimeError("未配置可用文字后端（模型与设置 → 后端管理）")

    # 2) 本机已登录的 Codex CLI 兜底（绝不走 claude）
    async with _free_lock:
        cli_res = await _run_local_cli(messages, json_mode=json_mode)
        if cli_res:
            return cli_res
        clean_msgs = []
        for m in messages:
            content = m.get("content")
            if isinstance(content, list):
                content = "\n".join(p.get("text", "") for p in content if p.get("type") == "text")
            clean_msgs.append({"role": m["role"], "content": content})
        body = {"model": FREE_MODEL, "messages": clean_msgs, "temperature": temp}
        res = await _post_once(FREE_URL, body, {})
        await asyncio.sleep(3.5)
        return res


def parse_json(s: str) -> dict:
    s = s.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    if m:
        s = m.group(1)
    a, b = s.find("{"), s.rfind("}")
    if a == -1 or b == -1:
        raise ValueError("AI 未返回有效 JSON")
    return json.loads(s[a:b + 1], strict=False)
