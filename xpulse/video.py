"""Video & cover rendering: edge-tts voice + ASS subtitles + ffmpeg composite in 3 aspect ratios."""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from . import config
from .util import client

SIZES = {"x": (1920, 1080), "xhs": (1080, 1440), "douyin": (1080, 1920)}
COVER_SIZES = {"x": (1920, 1080), "xhs": (1080, 1440), "douyin": (1080, 1920)}

FONT_CANDIDATES = [
    ("/System/Library/Fonts/Hiragino Sans GB.ttc", "Hiragino Sans GB"),
    ("/System/Library/Fonts/STHeiti Medium.ttc", "Heiti SC"),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "Noto Sans CJK SC"),
    ("/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", "Noto Sans CJK SC"),
    ("C:/Windows/Fonts/msyhbd.ttc", "Microsoft YaHei"),
]


def font() -> tuple[str, str]:
    for p, name in FONT_CANDIDATES:
        if Path(p).exists():
            return p, name
    return "", "Arial"


# ------------------------------------------------------------------ helpers
async def sh(*args: str, log=print) -> str:
    proc = await asyncio.create_subprocess_exec(*args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"{args[0]} 失败: {err.decode(errors='ignore')[-800:]}")
    return out.decode(errors="ignore")


async def duration(path: Path) -> float:
    if shutil.which("ffprobe"):
        out = await sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path))
        return float(json.loads(out)["format"]["duration"])
    proc = await asyncio.create_subprocess_exec("ffmpeg", "-i", str(path), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, err = await proc.communicate()
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err.decode(errors="ignore"))
    if not m:
        raise RuntimeError(f"无法读取音频时长: {path.name}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


REFERERS = {"douyinpic": "https://www.douyin.com/", "zhimg": "https://www.zhihu.com/", "hdslb": "https://www.bilibili.com/",
            "sinaimg": "https://weibo.com/", "xhscdn": "https://www.xiaohongshu.com/"}


def referer_for(url: str) -> str | None:
    return next((v for k, v in REFERERS.items() if k in url), None)


async def download(url: str, dest: Path) -> Path | None:
    if not url:
        return None
    try:
        h = {"Referer": referer_for(url)} if referer_for(url) else {}
        async with client(headers=h, timeout=60) as c:
            r = await c.get(url)
            r.raise_for_status()
            dest.write_bytes(r.content)
            return dest
    except Exception:
        return None


# ------------------------------------------------------------------ TTS + subtitles
def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?；;\n])", text)
    out = []
    for p in parts:
        p = p.strip()
        while len(p) > 16:  # 字幕每行 <=16 字
            cut = max(p.rfind(ch, 0, 16) for ch in "，,、 ")
            cut = cut if cut > 4 else 16
            out.append(p[:cut + 1].strip("，, "))
            p = p[cut + 1:].strip()
        if p:
            out.append(p.strip("，,"))
    return [o for o in out if o]


async def tts(text: str, voice: str, mp3: Path) -> list[tuple[float, float, str]]:
    """Returns subtitle cues (start, end, text) in seconds."""
    import edge_tts

    clean = re.sub(r"[#*\[\]【】]", "", text)
    try:
        comm = edge_tts.Communicate(clean, voice, boundary="SentenceBoundary")
    except TypeError:  # edge-tts < 7
        comm = edge_tts.Communicate(clean, voice)
    bounds = []
    with open(mp3, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] in ("SentenceBoundary", "WordBoundary"):
                bounds.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"], ch["type"]))
    total = await duration(mp3)
    # 把句子按比例拆成 <=16 字的字幕行
    cues = []
    sentences = [b for b in bounds if b[3] == "SentenceBoundary"]
    if not sentences:  # 没有边界信息：按字数均分
        lines = _split_sentences(clean)
        n = sum(len(x) for x in lines) or 1
        t = 0.0
        for ln in lines:
            d = total * len(ln) / n
            cues.append((t, t + d, ln))
            t += d
        return cues
    for s, e, txt, _ in sentences:
        lines = _split_sentences(txt)
        n = sum(len(x) for x in lines) or 1
        t = s
        for ln in lines:
            d = (e - s) * len(ln) / n
            cues.append((t, t + d, ln))
            t += d
    return cues


def _ass_time(t: float) -> str:
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


_KW_RE = re.compile(
    r"(\d+(?:\.\d+)?(?:[%万亿KkMm\+倍秒天星个]+)?|"
    r"\b(?:AI|GPT|LLM|Claude|Gemini|DeepSeek|GitHub|ComfyUI|Agent|MCP|API|OpenAI|Python)\b|"
    r"开源|免费|爆火|封神|神器|首次|刚刚|突破|核心|必看)"
)


def _highlight_ass(text: str) -> str:
    """在 ASS 字幕中把数字、核心词自动高亮为明黄色。"""
    return _KW_RE.sub(r"{\\c&H003DECFF&}\1{\\r}", text)


def write_ass(cues, path: Path, w: int, h: int) -> None:
    _, fname = font()
    fs = int(min(w, h) * 0.058)
    margin_v = int(h * (0.16 if h > w else 0.08))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{fname},{fs},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,{max(3, fs // 12)},1,2,40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [f"Dialogue: 0,{_ass_time(s)},{_ass_time(e)},Default,,0,0,0,,{_highlight_ass(t)}" for s, e, t in cues]
    path.write_text(head + "\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ images
def _fit_cover(img: Image.Image, w: int, h: int) -> Image.Image:
    r = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    l, t = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((l, t, l + w, t + h))


def _wrap(draw, text, fnt, maxw):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=fnt) > maxw and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def _pick_text_zone(im: Image.Image) -> str:
    """分析画面顶部 vs 底部的边缘复杂度，避开主体/人脸密集区域。"""
    edges = im.convert("L").resize((240, 240)).filter(ImageFilter.FIND_EDGES)
    top_busy = ImageStat.Stat(edges.crop((0, 0, 240, 80))).mean[0]
    bot_busy = ImageStat.Stat(edges.crop((0, 160, 240, 240))).mean[0]
    return "top" if top_busy * 1.25 < bot_busy else "bottom"


def make_cover(src: Path | None, text: str, tag: str, w: int, h: int, out: Path) -> Path:
    fpath, _ = font()
    base = Image.new("RGB", (w, h), (18, 22, 36))
    if src and src.exists():
        try:
            im = Image.open(src).convert("RGB")
            base = _fit_cover(im, w, h)
        except Exception:
            pass
    zone = _pick_text_zone(base)
    grad = Image.new("L", (1, h))
    for y in range(h):
        if zone == "bottom":
            v = int(230 * max(0, (y - h * 0.35) / (h * 0.65)) ** 1.3)
        else:
            v = int(230 * max(0, (h * 0.65 - y) / (h * 0.65)) ** 1.3)
        grad.putpixel((0, y), v)
    black = Image.new("RGB", (w, h), (0, 0, 0))
    base = Image.composite(black, base, grad.resize((w, h)))
    d = ImageDraw.Draw(base)
    fs = int(min(w, h) * 0.11)
    fnt = ImageFont.truetype(fpath, fs) if fpath else ImageFont.load_default()
    lines = _wrap(d, text, fnt, w * 0.86)[:3]
    block_h = len(lines) * int(fs * 1.25)
    y = int(h * 0.15) if zone == "top" else h - int(h * 0.08) - block_h
    for ln in lines:
        tw = d.textlength(ln, font=fnt)
        d.text(((w - tw) / 2, y), ln, font=fnt, fill=(255, 236, 61), stroke_width=max(3, fs // 14), stroke_fill=(0, 0, 0))
        y += int(fs * 1.25)
    if tag:
        tf = ImageFont.truetype(fpath, int(fs * 0.38)) if fpath else ImageFont.load_default()
        tw = d.textlength(tag, font=tf)
        pad = int(fs * 0.18)
        ty = h - int(fs * 0.38) - pad * 2 - 36 if zone == "top" else 40
        d.rounded_rectangle((40, ty, 40 + tw + pad * 2, ty + int(fs * 0.38) + pad * 2), radius=pad, fill=(255, 77, 79))
        d.text((40 + pad, ty + pad), tag, font=tf, fill="white")
    base.save(out, quality=92)
    return out


def make_title_png(text: str, w: int, out: Path) -> Path:
    fpath, _ = font()
    fs = int(w * 0.055)
    fnt = ImageFont.truetype(fpath, fs) if fpath else ImageFont.load_default()
    tmp = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines = _wrap(tmp, text, fnt, w * 0.88)[:2]
    h = int(len(lines) * fs * 1.3 + fs * 0.8)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((int(w * 0.04), 0, int(w * 0.96), h), radius=int(fs * 0.4), fill=(10, 12, 20, 190))
    y = int(fs * 0.4)
    for ln in lines:
        tw = d.textlength(ln, font=fnt)
        d.text(((w - tw) / 2, y), ln, font=fnt, fill=(255, 236, 61), stroke_width=2, stroke_fill=(0, 0, 0))
        y += int(fs * 1.3)
    img.save(out)
    return out


def placeholder_bg(text: str, out: Path) -> Path:
    img = Image.new("RGB", (1920, 1920), (24, 28, 48))
    d = ImageDraw.Draw(img)
    for i in range(0, 1920, 6):
        d.line([(0, i), (1920, i)], fill=(24 + i // 40, 28 + i // 60, 60 + i // 30))
    img = img.filter(ImageFilter.GaussianBlur(4))
    img.save(out)
    return out


async def make_bgm(total: float, out: Path) -> Path:
    """优先使用 data/bgm/*.mp3；若无则用 ffmpeg 合成柔和环境氛围铺底音。"""
    user_bgms = sorted(config.BGM.glob("*.mp3")) + sorted(config.BGM.glob("*.wav"))
    if user_bgms:
        return user_bgms[0]
    fade_out = max(0.5, total - 1.5)
    await sh(
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=220:duration={total:.2f}",
        "-f", "lavfi", "-i", f"sine=frequency=277.18:duration={total:.2f}",
        "-f", "lavfi", "-i", f"sine=frequency=329.63:duration={total:.2f}",
        "-filter_complex",
        f"[0:a][1:a][2:a]amix=inputs=3:normalize=1,lowpass=f=520,afade=t=in:d=1.2,afade=t=out:st={fade_out:.2f}:d=1.5[a]",
        "-map", "[a]", "-c:a", "aac", "-b:a", "96k", str(out),
    )
    return out


# ------------------------------------------------------------------ compose
async def compose(*, out: Path, size: tuple[int, int], audio: Path, ass: Path, title_png: Path,
                  anchor: Path | None, still: Path | None, total: float, bgm: Path | None = None,
                  bgm_vol: float = 0.12) -> Path:
    """Layout: blurred background + main visual (anchor video, or Ken-Burns still) + title card + subtitles + BGM."""
    w, h = size
    fps = 30
    frames = int(total * fps) + fps
    inputs: list[str] = []
    fc: list[str] = []
    if anchor:
        inputs += ["-stream_loop", "-1", "-i", str(anchor)]
    else:
        inputs += ["-i", str(still)]  # 单帧 -> zoompan 产生 frames 帧
    inputs += ["-i", str(audio), "-loop", "1", "-i", str(title_png)]
    idx_title = 2
    next_idx = 3
    blur = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=30:3,eq=brightness=-0.15,setsar=1"
    if anchor:
        fc.append(f"[0:v]fps={fps},split[a1][a2]")
        fc.append(f"[a1]{blur}[bg]")
        fc.append(f"[a2]scale={w}:{h}:force_original_aspect_ratio=decrease,setsar=1[fg]")
    else:
        fh = int(h * (0.62 if h > w else 1)) // 2 * 2
        fc.append(f"[0:v]scale={w * 2}:{fh * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{fh * 2},"
                  f"zoompan=z='min(zoom+0.0006,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{fh}:fps={fps},"
                  f"setsar=1,split[z1][z2]")
        fc.append(f"[z1]{blur}[bg]")
        fc.append("[z2]null[fg]")
    fc.append("[bg][fg]overlay=(W-w)/2:(H-h)/2[v1]")
    last = "v1"
    if anchor and still:
        inputs += ["-loop", "1", "-i", str(still)]
        cw = int(w * (0.86 if h > w else 0.42)) // 2 * 2
        fc.append(f"[{next_idx}:v]scale={cw}:-2,setsar=1[card]")
        pos = f"(W-w)/2:H*0.20" if h > w else "W*0.05:(H-h)/2"
        fc.append(f"[{last}][card]overlay={pos}[v2]")
        last = "v2"
        next_idx += 1
    fc.append(f"[{last}][{idx_title}:v]overlay=(W-w)/2:H*{0.06 if h > w else 0.04}[v3]")
    fontsdir = str(Path(font()[0]).parent) if font()[0] else "/tmp"
    ass_esc = str(ass).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    fc.append(f"[v3]subtitles='{ass_esc}':fontsdir='{fontsdir}'[vout]")
    audio_map = "1:a"
    if bgm and bgm.exists():
        inputs += ["-stream_loop", "-1", "-i", str(bgm)]
        fc.append(f"[{next_idx}:a]volume={bgm_vol:.2f}[bgm]")
        fc.append("[1:a][bgm]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]")
        audio_map = "[aout]"
    args = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[vout]", "-map", audio_map,
            "-t", f"{total:.2f}", "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
    await sh(*args)
    return out


def ffmpeg_ok() -> bool:
    return bool(shutil.which("ffmpeg"))
