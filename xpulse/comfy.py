"""ComfyUI HTTP client: upload inputs, fill a workflow template, queue it, collect the output video."""
from __future__ import annotations

import asyncio
import json
import random
import time
import uuid
from pathlib import Path

import httpx

from . import config


async def alive() -> dict | None:
    url = config.get()["comfy"]["url"]
    try:
        async with httpx.AsyncClient(timeout=3) as c:
            r = await c.get(f"{url}/system_stats")
            if r.status_code == 200:
                j = r.json()
                dev = (j.get("devices") or [{}])[0]
                return {"name": dev.get("name", "GPU"), "vram_gb": round((dev.get("vram_total") or 0) / 2**30, 1)}
    except Exception:
        return None
    return None


def workflow_path() -> Path:
    p = Path(config.get()["comfy"]["workflow"])
    return p if p.is_absolute() else config.ROOT / p


def _fill(obj, mapping: dict):
    if isinstance(obj, dict):
        return {k: _fill(v, mapping) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_fill(v, mapping) for v in obj]
    if isinstance(obj, str):
        if obj in mapping:  # 整值替换（保持数字类型，例如 SEED）
            return mapping[obj]
        for k, v in mapping.items():
            if k in obj:
                obj = obj.replace(k, str(v))
    return obj


async def upload(c: httpx.AsyncClient, url: str, path: Path) -> str:
    with open(path, "rb") as f:
        r = await c.post(f"{url}/upload/image", files={"image": (path.name, f)}, data={"overwrite": "true"})
    r.raise_for_status()
    j = r.json()
    return f"{j['subfolder']}/{j['name']}" if j.get("subfolder") else j["name"]


async def run_workflow(inputs: dict[str, Path | str], out_dir: Path, log=print) -> Path:
    """inputs: {"{{IMAGE}}": Path, "{{AUDIO}}": Path, "{{PROMPT}}": "text"} -> downloaded output video path."""
    cfg = config.get()["comfy"]
    url = cfg["url"]
    wf = json.loads(workflow_path().read_text())
    async with httpx.AsyncClient(timeout=120) as c:
        mapping: dict = {"{{SEED}}": random.randint(1, 2**31 - 1)}
        for k, v in inputs.items():
            mapping[k] = await upload(c, url, v) if isinstance(v, Path) else v
        wf = _fill(wf, mapping)
        r = await c.post(f"{url}/prompt", json={"prompt": wf, "client_id": str(uuid.uuid4())})
        if r.status_code != 200:
            raise RuntimeError(f"ComfyUI 拒绝工作流: {r.text[:300]}")
        pid = r.json()["prompt_id"]
        log(f"ComfyUI 已排队 prompt_id={pid}")
        t0 = time.time()
        while True:
            await asyncio.sleep(5)
            h = (await c.get(f"{url}/history/{pid}")).json()
            if pid in h:
                break
            if time.time() - t0 > cfg["timeout_s"]:
                raise TimeoutError("ComfyUI 生成超时")
        info = h[pid]
        if (info.get("status") or {}).get("status_str") == "error":
            raise RuntimeError(f"ComfyUI 执行失败: {json.dumps(info['status'])[:400]}")
        files = []
        for node in (info.get("outputs") or {}).values():
            for key in ("gifs", "videos", "video", "images"):
                for f in node.get(key) or []:
                    if isinstance(f, dict) and f.get("filename"):
                        files.append(f)
        vids = [f for f in files if f["filename"].lower().endswith((".mp4", ".webm", ".mov"))]
        if not vids:
            raise RuntimeError("ComfyUI 输出中没有视频文件")
        f = vids[-1]
        r = await c.get(f"{url}/view", params={"filename": f["filename"], "subfolder": f.get("subfolder", ""),
                                               "type": f.get("type", "output")})
        r.raise_for_status()
        out = out_dir / f"anchor{Path(f['filename']).suffix}"
        out.write_bytes(r.content)
        log(f"ComfyUI 输出 {out.name} ({time.time() - t0:.0f}s)")
        return out
