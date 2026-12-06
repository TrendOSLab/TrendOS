"""拍摄流水线 + 夜间排片调度.

job status: queued(排队待拍) -> rendering -> review(待早起审片) -> adopted(已采用)
            blocked(省电/风控拦截) / failed / rejected
"""
from __future__ import annotations

import asyncio
import platform
import re
import subprocess
import time
import traceback
from datetime import datetime
from pathlib import Path

from . import comfy, config, db, rewrite, video

_render_lock = asyncio.Lock()  # 单卡严格串行


def _log(job_id: int, msg: str) -> None:
    line = f"[{datetime.now():%H:%M:%S}] {msg}\n"
    db.exe("UPDATE jobs SET log=log||?, updated_at=? WHERE id=?", (line, time.time(), job_id))


def _set(job_id: int, **kw) -> None:
    sets = ",".join(f"{k}=?" for k in kw)
    vals = [db.dumps(v) if k == "outputs" else v for k, v in kw.items()]
    db.exe(f"UPDATE jobs SET {sets}, updated_at=? WHERE id=?", (*vals, time.time(), job_id))


def enqueue(item_id: str, priority: int = 0) -> int:
    ex = db.one("SELECT id FROM jobs WHERE item_id=? AND status IN ('queued','rendering','review')", (item_id,))
    if ex:
        if priority:
            db.exe("UPDATE jobs SET priority=? WHERE id=?", (priority, ex["id"]))
        return ex["id"]
    now = time.time()
    return db.exe("INSERT INTO jobs(item_id,status,priority,created_at,updated_at) VALUES(?,?,?,?,?)",
                  (item_id, "queued", priority, now, now))


def on_battery() -> bool:
    try:
        if platform.system() == "Darwin":
            return "Battery Power" in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout
        for p in Path("/sys/class/power_supply").glob("A*/online"):
            return p.read_text().strip() == "0"
    except Exception:
        pass
    return False


async def render(job_id: int) -> None:
    async with _render_lock:
        await _render(job_id)


async def _render(job_id: int) -> None:
    job = db.one("SELECT * FROM jobs WHERE id=?", (job_id,))
    it = db.one("SELECT * FROM items WHERE id=?", (job["item_id"],))
    sch = config.get()["schedule"]
    out_dir = config.OUTPUT / f"job{job_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    _set(job_id, status="rendering", error="")
    t0 = time.time()
    log = lambda m: _log(job_id, m)
    try:
        if not video.ffmpeg_ok():
            raise RuntimeError("未安装 ffmpeg")
        log("① 生成 4 轨文案")
        rw = await rewrite.rewrite(it["id"])
        script = rw.get("douyin_script") or it["title"]
        cover_text = rw.get("cover_text") or re.sub(r"^【[^】]+】", "", it["title"])[:12]

        log(f"② 配音 {sch['voice']}")
        mp3 = out_dir / "voice.mp3"
        cues = await video.tts(script, sch["voice"], mp3)
        total = await video.duration(mp3) + 0.6
        srt = out_dir / "subs.srt"
        srt.write_text("\n".join(
            f"{i + 1}\n{_srt_t(s)} --> {_srt_t(e)}\n{t}\n" for i, (s, e, t) in enumerate(cues)), encoding="utf-8")

        log("③ 下载实证画面")
        still = None
        img_url = it.get("image") or ""
        if img_url.startswith("/files/"):
            p = config.DATA / img_url[len("/files/"):]
            if p.exists():
                still = p
        elif img_url:
            still = await video.download(img_url, out_dir / "source.jpg")
        if not still:
            still = video.placeholder_bg(cover_text, out_dir / "source.jpg")

        bgm = None
        if sch.get("bgm_enabled", True):
            try:
                bgm = await video.make_bgm(total, out_dir / "bgm.m4a")
            except Exception as e:
                log(f"BGM 生成跳过: {e}")

        anchor = None
        anchor_img = sch.get("anchor_image")
        if anchor_img and Path(anchor_img).exists() and comfy.workflow_path().exists() and await comfy.alive():
            log("④ ComfyUI 数字人口播生成中…")
            try:
                anchor = await comfy.run_workflow(
                    {"{{IMAGE}}": Path(anchor_img), "{{AUDIO}}": mp3, "{{PROMPT}}": rw.get("hook", "")}, out_dir, log)
            except Exception as e:
                log(f"ComfyUI 失败，降级为图文动效: {e}")
        else:
            log("④ 未配置 ComfyUI 数字人 → 使用实证图 Ken-Burns 动效")

        outputs: dict = {"videos": {}, "covers": {}, "srt": str(srt.relative_to(config.DATA))}
        tag = {"github_trending": "#GitHub开源", "github_new": "#GitHub开源"}.get(it["source"], f"#{it.get('category') or '热点'}")
        for key, size in video.SIZES.items():
            log(f"⑤ 合成 {key} {size[0]}x{size[1]}")
            w, h = size
            ass = out_dir / f"subs_{key}.ass"
            video.write_ass(cues, ass, w, h)
            title_png = video.make_title_png(rw.get("hook") or cover_text, w, out_dir / f"title_{key}.png")
            mp4 = out_dir / f"{key}.mp4"
            await video.compose(out=mp4, size=size, audio=mp3, ass=ass, title_png=title_png,
                                anchor=anchor, still=still, total=total, bgm=bgm, bgm_vol=float(sch.get("bgm_volume", 0.12)))
            outputs["videos"][key] = str(mp4.relative_to(config.DATA))
            cw, ch = video.COVER_SIZES[key]
            cov = video.make_cover(still, cover_text, tag, cw, ch, out_dir / f"cover_{key}.jpg")
            outputs["covers"][key] = str(cov.relative_to(config.DATA))
        outputs["seconds"] = round(time.time() - t0, 1)
        outputs["duration"] = round(total, 1)
        _set(job_id, status="review", outputs=outputs)
        log(f"✅ 完成，用时 {outputs['seconds']}s，等待审片")
    except Exception as e:
        _set(job_id, status="failed", error=str(e)[:800])
        log("❌ " + traceback.format_exc()[-1500:])


def _srt_t(t: float) -> str:
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"


# ------------------------------------------------------------------ nightly scheduler
def _in_window(now: datetime, start: str, end: str) -> bool:
    cur = now.strftime("%H:%M")
    return start <= cur < end if start <= end else (cur >= start or cur < end)


def _night_key(now: datetime) -> str:
    return now.strftime("%Y-%m-%d")


async def scheduler_loop() -> None:
    while True:
        try:
            await _tick()
        except Exception:
            traceback.print_exc()
        await asyncio.sleep(60)


async def _tick() -> None:
    sch = config.get()["schedule"]
    if not sch.get("enabled") or _render_lock.locked():
        return
    now = datetime.now()
    if not _in_window(now, sch["window_start"], sch["window_end"]):
        return
    since = time.time() - 12 * 3600
    done = db.one("SELECT COUNT(*) n FROM jobs WHERE status IN ('review','adopted','rendering') AND updated_at>?", (since,))["n"]
    if done >= sch["per_night"]:
        return
    job = db.one("SELECT j.* FROM jobs j JOIN items i ON i.id=j.item_id WHERE j.status='queued' "
                 "ORDER BY j.priority DESC, i.score DESC LIMIT 1")
    if not job:  # 自动挑选：流量分达标、非高危、近 24h
        it = db.one("SELECT * FROM items WHERE score>=? AND risky=0 AND status!='ignored' AND published_at>? "
                    "AND id NOT IN (SELECT item_id FROM jobs) ORDER BY score DESC LIMIT 1",
                    (sch["threshold"], time.time() - 86400))
        if not it:
            return
        job = db.one("SELECT * FROM jobs WHERE id=?", (enqueue(it["id"]),))
    if sch.get("skip_on_battery") and on_battery():
        _set(job["id"], status="blocked")
        _log(job["id"], "🔋 省电拦截：当前使用电池供电，跳过本次拍摄（插电后可在审发台重新排队）")
        return
    asyncio.create_task(render(job["id"]))
