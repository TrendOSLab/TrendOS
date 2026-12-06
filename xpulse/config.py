"""Settings: defaults merged with values persisted in the DB (editable from the UI)."""
from __future__ import annotations

import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
MEDIA = DATA / "media"
OUTPUT = DATA / "output"
BGM = DATA / "bgm"
for _d in (DATA, MEDIA, OUTPUT, BGM):
    _d.mkdir(parents=True, exist_ok=True)

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

DEFAULTS: dict = {
    "llm": {
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "",
        "model": "deepseek-chat",
        "vision_model": "",  # optional, e.g. gpt-4o-mini / gemini-2.0-flash for 看图
        "temperature": 0.8,
        "auto_translate": True,   # 抓取后自动翻译高分英文标题
        "free_fallback": True,    # 未填 Key 时自动走免 Key 通道
    },
    "persona": {
        "name": "",               # 账号名称 / IP 称呼
        "positioning": "",        # 账号定位（如：AI 效率实战派 / 独立开发者）
        "audience": "",           # 目标读者（如：想用 AI 提效的职场人与副业创业者）
        "tone": "犀利真诚、克制不油腻、多用真实数字与一线实操细节",
        "banned_words": "总而言之,综上所述,显而易见,不得不说,划时代,赋能,抓手",
        "cta_hook": "",           # 常用结尾引流/互动钩子
    },
    "wechat_mp": {
        "appid": "",
        "appsecret": "",
    },
    "fetch": {
        "interval_min": 15,         # 普通源刷新间隔
        "x_interval_min": 30,       # X 源刷新间隔（别太频繁，保护小号）
        "keep_hours": 72,
        "deals_proxy": "",          # 羊毛空间可选局部代理（如 http://127.0.0.1:7890），留空直连
        "enabled_sources": [
            "douyin_hot", "zhihu_hot", "weibo_hot", "bili_hot", "xhs_hot",
            "github_trending", "github_new", "hn_front", "show_hn",
            "producthunt", "rss", "x_watch", "x_search",
        ],
    },
    "x": {
        # 抓取后端优先级: twikit(Cookie 小号) -> cdp(已登录的 Chrome 9222) -> syndication(免登录, 限流)
        "backends": ["twikit", "cdp", "discover", "syndication"],
        "cdp_url": "http://127.0.0.1:9333",
        "watch_accounts": ["OpenAI", "AnthropicAI", "GoogleDeepMind", "karpathy", "sama", "elonmusk", "VitalikButerin", "cz_binance"],
        "search_queries": [
            "AI agent min_faves:500 lang:en",
            "open source min_faves:1000",
            "AI 工具 min_faves:200 lang:zh",
            "bitcoin min_faves:2000",
        ],
        "per_query": 20,
        "min_delay_s": 4,
        "max_delay_s": 11,
    },
    "github": {"token": "", "new_days": 7, "new_min_stars": 300, "fetch_readme_img": True},
    "reddit": {"subreddits": ["LocalLLaMA", "artificial", "SideProject"]},
    "rss": {
        "feeds": [
            {"name": "量子位", "url": "https://www.qbitai.com/feed"},
            {"name": "36氪", "url": "https://36kr.com/feed"},
            {"name": "PANews", "url": "https://www.panewslab.com/rss.xml?lang=zh&type=NORMAL"},
            {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/"},
        ]
    },
    "risk": {
        "filter": True,
        "keywords": ["习近平", "六四", "法轮", "台独", "疆独", "政变", "枪击", "色情", "赌博", "博彩", "裸", "约炮", "代开发票"],
    },
    "categories": {
        "AI / 工具": [
            "ai", "gpt", "llm", "claude", "gemini", "openai", "anthropic", "deepseek", "qwen", "llama", "gemma",
            "模型", "智能体", "agent", "mcp", "skill", "开源", "github", "open-source", "open source", "comfyui",
            "sora", "veo", "midjourney", "cursor", "codex", "大模型", "机器人", "算力", "芯片", "nvidia", "英伟达",
            "工具", "神器", "框架", "插件", "downloader", "cli", "sdk", "api", "docker", "nginx", "server",
            "database", "workflow", "automation", "editor", "browser", "python", "rust", "typescript", "producthunt",
            "代码", "编程", "开发", "软件", "效率", "部署",
        ],
        "Crypto": [
            "bitcoin", "btc", "ethereum", "crypto", "solana", "xrp", "doge", "usdt", "usdc",
            "加密货币", "加密资产", "加密市场", "加密项目", "币圈", "币价", "虚拟币", "数字货币", "比特币", "以太坊", "链上", "区块链", "blockchain", "binance", "币安", "coinbase", "okx", "web3", "memecoin",
            "空投", "airdrop", "defi", "稳定币", "stablecoin", "nft", "coindesk", "polymarket",
        ],
    },
    "daily_ratio": {"泛流量": 3, "AI / 工具": 2, "Crypto": 1},
    "schedule": {
        "enabled": True,
        "window_start": "02:00",
        "window_end": "07:00",
        "per_night": 2,
        "threshold": 78,
        "voice": "zh-CN-XiaoxiaoNeural",
        "anchor_name": "F04 温柔通透主播",
        "anchor_image": "",          # 主播形象图（数字人用），本地路径
        "skip_on_battery": True,     # 省电拦截：笔记本用电池时不开拍
        "bgm_enabled": True,         # 自动混入轻音乐 BGM
        "bgm_volume": 0.12,          # BGM 音量（避让人声）
    },
    "comfy": {
        "url": "http://127.0.0.1:8188",
        "workflow": "workflows/digital_human.api.json",  # ComfyUI "Save (API format)" 导出的工作流
        "timeout_s": 1800,
    },
    "publish": {"cdp_url": "http://127.0.0.1:9333"},
}

_runtime: dict = copy.deepcopy(DEFAULTS)


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def get() -> dict:
    return _runtime


def active_proxy() -> str | None:
    """返回当前实际在线的局部代理地址；若配置的是本机端口但未监听（如关闭了 Clash），自动回退直连 None。"""
    p = (_runtime.get("fetch", {}).get("deals_proxy") or "").strip()
    if not p:
        return None
    try:
        import socket
        from urllib.parse import urlparse
        u = urlparse(p if "://" in p else f"http://{p}")
        host = u.hostname or ""
        port = u.port
        if host in ("127.0.0.1", "localhost", "::1") and port:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.15)
                if s.connect_ex(("127.0.0.1", port)) != 0:
                    return None
    except Exception:
        pass
    return p


def load(overrides: dict) -> None:
    global _runtime
    _runtime = deep_merge(DEFAULTS, overrides)
