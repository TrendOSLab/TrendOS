from __future__ import annotations

import asyncio
import hashlib
import random
import re
import time
from email.utils import parsedate_to_datetime

import httpx

from . import config


def client(**kw) -> httpx.AsyncClient:
    headers = {"User-Agent": config.UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    headers.update(kw.pop("headers", {}))
    kw.setdefault("trust_env", False)
    return httpx.AsyncClient(headers=headers, timeout=kw.pop("timeout", 20), follow_redirects=True, **kw)


def parse_heat(v) -> int:
    """'2040 万热度' / '1.2亿' / '12.3k' / 784 -> int"""
    if v is None:
        return 0
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).replace(",", "").strip()
    m = re.search(r"([\d.]+)\s*(亿|万|w|W|k|K|m|M)?", s)
    if not m:
        return 0
    n = float(m.group(1))
    mult = {"亿": 1e8, "万": 1e4, "w": 1e4, "W": 1e4, "k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6}.get(m.group(2) or "", 1)
    return int(n * mult)


def parse_time(v) -> float:
    if not v:
        return time.time()
    if isinstance(v, (int, float)):
        return float(v / 1000 if v > 1e12 else v)
    s = str(v).strip()
    try:
        return parsedate_to_datetime(s).timestamp()
    except Exception:
        pass
    from datetime import datetime
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S.%fZ", "%a %b %d %H:%M:%S %z %Y"):
        try:
            dt = datetime.strptime(s, fmt)
            if dt.tzinfo is None:
                from datetime import timezone
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except Exception:
            continue
    return time.time()


def strip_html(s: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s or "", flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    for a, b in (("&nbsp;", " "), ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def short_hash(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()[:12]


async def human_delay(lo: float, hi: float) -> None:
    await asyncio.sleep(random.uniform(lo, hi))


def fmt_num(n: int) -> str:
    if n >= 1e8:
        return f"{n / 1e8:.1f}亿"
    if n >= 1e4:
        return f"{n / 1e4:.0f}万"
    return str(n)
