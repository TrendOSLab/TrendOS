#!/usr/bin/env python3
"""Fetch public RSS news and write events.js for the war-room dashboard.

Stdlib only, no API keys. Run it on a schedule (launchd) to refresh:
    python3 fetch_news.py            # writes events.js next to this file

- Chinese sources are used as-is.
- English headlines are translated to Chinese with Google's public
  translate endpoint (no key; unofficial, may stop working). Results are
  cached in translate_cache.json. If translation fails, the English title is kept.
- Region, category and severity are assigned by keyword matching, so they are rough.
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "events.js"
CACHE = HERE / "translate_cache.json"
MAX_AGE_HOURS = 24
MAX_EVENTS = 260

# (name, url, language)
FEEDS = [
    ("BBC 中文", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml", "zh"),
    ("DW 中文", "https://rss.dw.com/xml/rss-chi-all", "zh"),
    ("RFI 中文", "https://www.rfi.fr/cn/rss", "zh"),
    ("FT 中文网", "https://www.ftchinese.com/rss/news", "zh"),
    ("36氪", "https://36kr.com/feed", "zh", "ai"),
    ("PANews", "https://www.panewslab.com/rss.xml?lang=zh&type=NORMAL", "zh", "news"),
    ("量子位", "https://www.qbitai.com/feed", "zh", "ai"),
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/", "en", "ai"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", "en", "ai"),
    ("MIT 科技评论 AI", "https://www.technologyreview.com/topic/artificial-intelligence/feed", "en", "ai"),
    ("Hacker News AI", "https://hnrss.org/newest?q=AI&points=100", "en", "ai"),
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "en"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "en"),
    ("The Guardian", "https://www.theguardian.com/world/rss", "en"),
    ("NPR World", "https://feeds.npr.org/1004/rss.xml", "en"),
    ("France 24", "https://www.france24.com/en/rss", "en"),
]

# Keywords in English and Chinese. Matching runs on the original title plus the Chinese title.
REGION_KEYWORDS = [
    ("中东", ["israel", "gaza", "iran", "iraq", "syria", "lebanon", "yemen", "saudi", "middle east", "red sea", "houthi",
              "以色列", "加沙", "伊朗", "伊拉克", "叙利亚", "黎巴嫩", "也门", "沙特", "红海", "胡塞", "中东"]),
    ("东欧", ["ukraine", "russia", "moscow", "kyiv", "kiev", "belarus", "poland", "crimea",
              "乌克兰", "俄罗斯", "莫斯科", "基辅", "白俄罗斯", "波兰", "克里米亚"]),
    ("西欧", ["france", "germany", "berlin", "paris", "london", "britain", "european union", "brussels", "spain", "italy",
              "法国", "德国", "柏林", "巴黎", "伦敦", "英国", "欧盟", "布鲁塞尔", "西班牙", "意大利"]),
    ("北美", ["united states", "u.s.", "washington", "trump", "biden", "canada", "mexico", "new york", "california", "white house",
              "美国", "华盛顿", "特朗普", "拜登", "加拿大", "墨西哥", "纽约", "白宫"]),
    ("南美", ["brazil", "argentina", "venezuela", "colombia", "chile", "peru", "latin america", "lula",
              "巴西", "阿根廷", "委内瑞拉", "哥伦比亚", "智利", "秘鲁", "拉美"]),
    ("非洲", ["africa", "sudan", "nigeria", "kenya", "ethiopia", "congo", "south africa", "sahel", "somalia", "egypt",
              "非洲", "苏丹", "尼日利亚", "肯尼亚", "埃塞俄比亚", "刚果", "南非", "索马里", "埃及"]),
    ("南亚", ["india", "pakistan", "bangladesh", "sri lanka", "afghanistan", "kashmir", "nepal",
              "印度", "巴基斯坦", "孟加拉", "斯里兰卡", "阿富汗", "克什米尔", "尼泊尔"]),
    ("东亚", ["china", "beijing", "taiwan", "japan", "tokyo", "korea", "seoul", "hong kong",
              "中国", "北京", "台湾", "日本", "东京", "韩国", "首尔", "香港"]),
    ("东南亚", ["myanmar", "thailand", "vietnam", "philippines", "indonesia", "malaysia", "cambodia", "singapore",
                "缅甸", "泰国", "越南", "菲律宾", "印尼", "马来西亚", "柬埔寨", "新加坡"]),
    ("大洋洲", ["australia", "new zealand", "sydney", "canberra", "澳大利亚", "新西兰", "悉尼", "堪培拉"]),
]

CATEGORY_KEYWORDS = [
    ("安全", ["war", "attack", "strike", "military", "troops", "missile", "killed", "shooting", "bomb", "ceasefire", "army",
              "战争", "袭击", "打击", "军事", "导弹", "死亡", "枪击", "炸弹", "停火", "军队"]),
    ("能源", ["oil", "gas", "energy", "opec", "nuclear", "pipeline", "electricity", "coal", "renewable",
              "石油", "天然气", "能源", "油价", "核电", "管道", "电力", "煤炭"]),
    ("科技", ["artificial intelligence", "chip", "semiconductor", "tech", "cyber", "software", "data breach", "startup", "space",
              "人工智能", "芯片", "半导体", "科技", "网络安全", "数据泄露", "太空"]),
    ("经济", ["economy", "inflation", "interest rate", "tariff", "trade", "market", "stocks", "growth", "debt", "imf", "gdp",
              "经济", "通胀", "通货膨胀", "利率", "关税", "贸易", "市场", "股市", "债务"]),
    ("政治", ["election", "parliament", "president", "minister", "government", "vote", "summit", "talks", "treaty", "sanctions", "court",
              "选举", "议会", "总统", "部长", "政府", "投票", "峰会", "会谈", "条约", "制裁", "法院"]),
    ("社会", ["climate", "flood", "earthquake", "storm", "protest", "health", "disease", "migrant", "refugee", "hospital",
              "气候", "洪水", "地震", "风暴", "抗议", "健康", "疾病", "移民", "难民", "医院"]),
]

# Named places for map markers: (display name, lon, lat, keywords in English or Chinese)
PLACES = [
    ("华盛顿", -77.0, 38.9, ["washington", "white house", "华盛顿", "白宫"]),
    ("纽约", -74.0, 40.7, ["new york", "纽约"]),
    ("墨西哥城", -99.1, 19.4, ["mexico city", "墨西哥城"]),
    ("圣保罗", -46.6, -23.5, ["sao paulo", "são paulo", "brazil", "巴西"]),
    ("布宜诺斯艾利斯", -58.4, -34.6, ["buenos aires", "阿根廷"]),
    ("伦敦", -0.1, 51.5, ["london", "britain", "uk ", "英国", "伦敦"]),
    ("巴黎", 2.35, 48.9, ["paris", "france", "法国", "巴黎"]),
    ("柏林", 13.4, 52.5, ["berlin", "germany", "德国", "柏林"]),
    ("布鲁塞尔", 4.35, 50.8, ["brussels", "欧盟", "布鲁塞尔", "european union"]),
    ("基辅", 30.5, 50.4, ["kyiv", "kiev", "ukraine", "乌克兰", "基辅"]),
    ("莫斯科", 37.6, 55.8, ["moscow", "russia", "俄罗斯", "莫斯科"]),
    ("加沙", 34.4, 31.5, ["gaza", "加沙"]),
    ("耶路撒冷", 35.2, 31.8, ["jerusalem", "israel", "以色列", "耶路撒冷"]),
    ("德黑兰", 51.4, 35.7, ["tehran", "iran", "伊朗", "德黑兰"]),
    ("开罗", 31.2, 30.0, ["cairo", "egypt", "埃及", "开罗"]),
    ("苏丹", 32.5, 15.6, ["sudan", "苏丹"]),
    ("内罗毕", 36.8, -1.3, ["nairobi", "kenya", "肯尼亚", "内罗毕"]),
    ("拉各斯", 3.4, 6.5, ["lagos", "nigeria", "尼日利亚", "拉各斯"]),
    ("新德里", 77.2, 28.6, ["new delhi", "delhi", "india", "印度", "新德里"]),
    ("伊斯兰堡", 73.0, 33.7, ["islamabad", "pakistan", "巴基斯坦", "伊斯兰堡"]),
    ("北京", 116.4, 39.9, ["beijing", "china", "中国", "北京"]),
    ("台北", 121.6, 25.0, ["taiwan", "台湾", "台北"]),
    ("东京", 139.7, 35.7, ["tokyo", "japan", "日本", "东京"]),
    ("首尔", 127.0, 37.6, ["seoul", "korea", "韩国", "首尔"]),
    ("曼谷", 100.5, 13.8, ["bangkok", "thailand", "泰国", "曼谷"]),
    ("仰光", 96.2, 16.9, ["myanmar", "缅甸", "仰光"]),
    ("雅加达", 106.8, -6.2, ["jakarta", "indonesia", "印尼", "雅加达"]),
    ("悉尼", 151.2, -33.9, ["sydney", "australia", "澳大利亚", "悉尼"]),
]

HIGH_SEV = ["killed", "dead", "war", "attack", "explosion", "earthquake", "crisis", "emergency", "invasion", "collapse", "massacre",
            "死亡", "战争", "袭击", "爆炸", "地震", "危机", "紧急", "入侵", "崩溃", "遇难"]
MID_SEV = ["sanctions", "tariff", "election", "talks", "protest", "strike", "outbreak", "recall", "deal", "summit",
           "制裁", "关税", "选举", "会谈", "抗议", "罢工", "疫情", "峰会", "协议"]


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "war-room-fetch/0.2"})
    with _DIRECT_OPENER.open(req, timeout=timeout) as r:
        return r.read()


def local(tag):
    return tag.rsplit("}", 1)[-1]


def child_text(item, name):
    for el in item:
        if local(el.tag) == name and el.text:
            return html.unescape(el.text).strip()
    return ""


def parse_time(s):
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def first_match(text, table, default):
    low = " " + text.lower() + " "
    for name, words in table:
        if any(w in low for w in words):
            return name
    return default


def severity(text):
    low = text.lower()
    if any(w in low for w in HIGH_SEV):
        return 4
    if any(w in low for w in MID_SEV):
        return 3
    return 2


GOOGLE_KEY_FILE = Path.home() / ".config" / "google-translate" / "api_key"
KEY_REJECTED = HERE / ".translate_key_rejected"


def official_key_usable():
    if not GOOGLE_KEY_FILE.exists() or not GOOGLE_KEY_FILE.read_text(encoding="utf-8").strip():
        return False
    # a rejected key is retried only after the user replaces the key file
    return not KEY_REJECTED.exists() or GOOGLE_KEY_FILE.stat().st_mtime > KEY_REJECTED.stat().st_mtime


def translate_official(texts, cache):
    """Google Cloud Translation API v2 with the user's key. Batches of 100.
    Returns "ok", "limited" (request failed) or "idle"."""
    todo = [t for t in dict.fromkeys(texts) if t not in cache]
    if not todo:
        return "idle"
    key = GOOGLE_KEY_FILE.read_text(encoding="utf-8").strip()
    url = "https://translation.googleapis.com/language/translate/v2?" + urllib.parse.urlencode({"key": key})
    for i in range(0, len(todo), 100):
        chunk = todo[i:i + 100]
        body = json.dumps({"q": chunk, "source": "en", "target": "zh-CN", "format": "text"}).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.loads(r.read())["data"]["translations"]
        except urllib.error.HTTPError as exc:
            # never print the URL: it carries the key
            msg = exc.read().decode(errors="replace")[:200]
            print(f"[translate official] HTTP {exc.code}: {msg}", file=sys.stderr)
            if exc.code in (401, 403):
                KEY_REJECTED.touch()  # skip the official API until the key file changes
            return "limited"
        except Exception as exc:
            print(f"[translate official] {type(exc).__name__}", file=sys.stderr)
            return "limited"
        cache.update({src: html.unescape(t["translatedText"]) for src, t in zip(chunk, out)})
    return "ok"


def translate_ai(texts, cache, max_items=60):
    """使用免 Key 免费 AI 通道批量把英文标题精准翻成简体中文（直连国内可用，无需 Google 翻译）。"""
    todo = [t for t in dict.fromkeys(texts) if t and t not in cache and not re.search(r"[\u4e00-\u9fff]", t)][:max_items]
    if not todo:
        return "idle"
    ok_any = False
    for start in range(0, len(todo), 25):
        chunk = todo[start:start + 25]
        numbered = "\n".join(f"{i}. {t}" for i, t in enumerate(chunk))
        prompt = (
            "把下面每条英文新闻标题或地名精准翻译成地道简体中文（保留专有名词缩写如 AI/GPT/NATO/EU）。\n"
            f"严格只输出 JSON：{{\"t\": {{\"0\": \"中文\", ...}}}}\n\n{numbered}"
        )
        body = json.dumps({"model": "openai", "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}).encode()
        req = urllib.request.Request(
            "https://text.pollinations.ai/openai", data=body,
            headers={"Content-Type": "application/json", "User-Agent": "TrendOS/1.0"},
        )
        try:
            with _DIRECT_OPENER.open(req, timeout=45) as r:
                content = json.loads(r.read())["choices"][0]["message"]["content"]
            a, b = content.find("{"), content.rfind("}")
            mapped = json.loads(content[a:b + 1], strict=False).get("t") or {}
            for i, src in enumerate(chunk):
                zh = mapped.get(str(i))
                if zh and re.search(r"[\u4e00-\u9fff]", zh):
                    cache[src] = zh.strip()
                    ok_any = True
        except Exception as exc:
            print(f"[translate ai skip] {exc}", file=sys.stderr)
            break
        if start + 25 < len(todo):
            time.sleep(2.5)
    return "ok" if ok_any else "limited"


def translate(texts, cache, budget=4500):
    """Use official API if configured, else public Google endpoint, else built-in free AI."""
    if official_key_usable():
        status = translate_official(texts, cache)
        if status != "limited":
            return status
    status = translate_once(texts, cache, budget)
    if status == "limited":
        return translate_ai(texts, cache)
    return status


def translate_once(texts, cache, budget=4500):
    """One request per run: translate as many uncached titles as fit in `budget`
    characters, in the order given (callers pass the most important first).
    Returns "ok", "limited" (rate-limited / failed) or "idle" (nothing to do)."""
    todo, size = [], 0
    for t in dict.fromkeys(texts):
        if t in cache or "\n" in t:
            continue
        if size + len(t) + 1 > budget:
            break
        todo.append(t)
        size += len(t) + 1
    if not todo:
        return "idle"
    url = "https://translate.googleapis.com/translate_a/single"
    body = urllib.parse.urlencode({"client": "gtx", "sl": "en", "tl": "zh-CN", "dt": "t", "q": "\n".join(todo)}).encode()
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())
        zh = "".join(seg[0] for seg in data[0] if seg and seg[0])
    except Exception as exc:
        print(f"[translate skip] {exc}", file=sys.stderr)
        return "limited"
    parts = [p.strip() for p in zh.split("\n")]
    if len(parts) != len(todo):
        print(f"[translate skip] line count {len(parts)} != {len(todo)}", file=sys.stderr)
        return "limited"
    cache.update(dict(zip(todo, parts)))
    return "ok"


# ---------- story clustering: same story from several outlets ----------
EN_STOP = set("the and for with from that this are was his her its has have over into after says said will new more than "
              "about their they who how why what when live updates update news amid among against could would also back "
              "first year years just been were being does what which while across where there then them".split())

# Single words lose their context when machine-translated; fix the common news senses.
GLOSS_FIX = {
    "midterm": "中期选举", "midterms": "中期选举", "race": "选战", "races": "选战", "seat": "席位", "seats": "席位",
    "flip": "翻盘", "flips": "翻盘", "polls": "民调", "poll": "民调", "strike": "打击", "strikes": "打击",
    "talks": "谈判", "deal": "协议", "aid": "援助", "ceasefire": "停火", "house": "众议院", "governor": "州长",
    "threats": "威胁", "court": "法院", "vote": "投票", "votes": "选票", "tariffs": "关税", "attack": "袭击",
}


def story_tokens(e):
    """Chinese character bigrams when a Chinese title exists, otherwise English words."""
    zh = e.get("zh") or ""
    if re.search(r"[一-鿿]", zh):
        chars = re.sub(r"[^一-鿿]", "", zh)
        return {chars[i:i + 2] for i in range(len(chars) - 1)}
    words = re.findall(r"[a-z][a-z'\-]{2,}", e["orig"].lower())
    return {w for w in words if w not in EN_STOP}


def cluster(events):
    """Greedy single-pass clustering by Jaccard similarity. Adds `story` and `nsrc`."""
    groups = []  # [token set, [events]]
    for e in events:
        toks = story_tokens(e)
        best, best_sim = None, 0.0
        for g in groups:
            inter = len(toks & g[0])
            if not inter:
                continue
            sim = inter / len(toks | g[0])
            if sim > best_sim:
                best, best_sim = g, sim
        if best is not None and best_sim >= 0.2:
            best[1].append(e)
            best[0] |= toks
        else:
            groups.append([set(toks), [e]])
    for i, (_, members) in enumerate(groups):
        srcs = {m["src"] for m in members}
        for m in members:
            m["story"] = f"s{i}"
            m["nsrc"] = len(srcs)
    return events


# ---------- hazards with real coordinates (no keys) ----------
def fetch_quakes():
    try:
        data = json.loads(fetch("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson"))
    except Exception as exc:
        print(f"[skip] USGS: {exc}", file=sys.stderr)
        return [], False
    out = []
    for f in data.get("features", []):
        p, g = f["properties"], f["geometry"]["coordinates"]
        mag = p.get("mag") or 0
        out.append({
            "kind": "quake", "title": f"M{mag:.1f} 地震 · {p.get('place') or '未知地点'}",
            "geo": [g[0], g[1]], "ts": p.get("time"), "mag": mag, "link": p.get("url"),
            "sev": 4 if mag >= 6.5 else 3 if mag >= 5.5 else 2,
        })
    return out, True


GDACS_TYPE = {"EQ": "地震", "TC": "热带气旋", "FL": "洪水", "VO": "火山", "DR": "干旱", "WF": "山火", "TS": "海啸"}


def fetch_gdacs():
    try:
        root = ET.fromstring(fetch("https://www.gdacs.org/xml/rss.xml"))
    except Exception as exc:
        print(f"[skip] GDACS: {exc}", file=sys.stderr)
        return [], False
    out = []
    for item in root.iter():
        if local(item.tag) != "item":
            continue
        level = child_text(item, "alertlevel")
        if level not in ("Orange", "Red"):
            continue  # Green alerts are too many and too minor for the map
        point = child_text(item, "point").split()
        if len(point) != 2:
            continue
        kind = GDACS_TYPE.get(child_text(item, "eventtype"), "灾害")
        country = child_text(item, "country") or ""
        when = parse_time(child_text(item, "pubDate"))
        if when is None or time.time() - when.timestamp() > 7 * 86400:
            continue  # long-running alerts (e.g. droughts) can be months old; keep the last 7 days only
        if len(country) > 40:
            country = country.split(",")[0].strip() + " 等多国"
        out.append({
            "kind": "disaster", "title": f"{'红色' if level == 'Red' else '橙色'}预警 · {kind}{(' · ' + country) if country else ''}",
            "geo": [float(point[1]), float(point[0])], "ts": int(when.timestamp() * 1000) if when else None,
            "level": level, "link": child_text(item, "link"), "sev": 4 if level == "Red" else 3,
        })
    return out, True


def read_feed(name, url, lang, cutoff, track="news"):
    try:
        root = ET.fromstring(fetch(url, timeout=7))
    except Exception as exc:
        print(f"[skip] {name}: {exc}", file=sys.stderr)
        return [], False
    out = []
    for item in root.iter():
        if local(item.tag) not in ("item", "entry"):  # RSS <item> or Atom <entry>
            continue
        title = child_text(item, "title")
        link = child_text(item, "link")
        if not link:  # Atom: <link href="..."/>
            for el in item:
                if local(el.tag) == "link" and el.get("href") and el.get("rel", "alternate") == "alternate":
                    link = el.get("href")
                    break
        when = parse_time(child_text(item, "pubDate") or child_text(item, "published") or child_text(item, "updated"))
        if not title or when is None or when < cutoff:
            continue
        out.append({"orig": title, "lang": lang, "link": link, "src": name, "ts": int(when.timestamp() * 1000), "track": track})
    return out, True


def main():
    cutoff = datetime.fromtimestamp(time.time() - MAX_AGE_HOURS * 3600, tz=timezone.utc)
    events, sources = [], []
    ai_cutoff = datetime.fromtimestamp(time.time() - 48 * 3600, tz=timezone.utc)

    def _run_feed(feed):
        name, url, lang = feed[:3]
        track = feed[3] if len(feed) > 3 else "news"
        items, ok = read_feed(name, url, lang, ai_cutoff if track == "ai" else cutoff, track)
        return {"name": name, "url": url, "ok": ok, "count": len(items), "track": track}, items

    with ThreadPoolExecutor(max_workers=10) as ex:
        for src_info, items in ex.map(_run_feed, FEEDS):
            sources.append(src_info)
            events.extend(items)

    # de-duplicate by normalised original title, keep newest
    seen, unique = set(), []
    for e in sorted(events, key=lambda e: e["ts"], reverse=True):
        key = re.sub(r"\W+", "", e["orig"].lower())[:60]
        if key in seen:
            continue
        seen.add(key)
        unique.append(e)
    unique = unique[:MAX_EVENTS]

    # translate: one request per run, most severe and newest first; the rest fills in on later runs
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    en = [e for e in unique if e["lang"] != "zh"]
    en.sort(key=lambda e: (-severity(e["orig"]), -e["ts"]))
    tr_status = translate([e["orig"] for e in en], cache)
    translated = 0
    for e in unique:
        if e["lang"] == "zh":
            e["zh"] = e["orig"]
        else:
            e["zh"] = cache.get(e["orig"]) or e["orig"]
            translated += 1 if e["zh"] != e["orig"] else 0
        blob = e["orig"] + " " + e["zh"]
        e["region"] = first_match(blob, REGION_KEYWORDS, "全球")
        if e["track"] == "ai":
            e["cat"], e["sev"] = "AI", min(3, severity(blob))
        else:
            e["cat"], e["sev"] = first_match(blob, CATEGORY_KEYWORDS, "社会"), severity(blob)
        e["place"], e["geo"] = None, None
        low = " " + blob.lower() + " "
        for name, lon, lat, words in PLACES:
            if any(w in low for w in words):
                e["place"], e["geo"] = name, [lon, lat]
                break
    cluster(unique)

    # glossary for the "rising signals" panel: frequent English words -> Chinese (cached, one request)
    counts = {}
    for e in unique:
        if e["lang"] == "zh":
            continue
        for w in {w for w in re.findall(r"[a-z][a-z'\-]{3,}", e["orig"].lower()) if w not in EN_STOP}:
            counts[w] = counts.get(w, 0) + 1
    top_words = [w for w, n in sorted(counts.items(), key=lambda x: -x[1]) if n >= 2][:60]
    if tr_status != "limited":
        time.sleep(2)
        translate(top_words, cache, budget=1500)
    glossary = {w: GLOSS_FIX.get(w) or cache[w] for w in top_words if w in cache or w in GLOSS_FIX}
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")

    final = []
    for i, e in enumerate(unique):
        final.append({
            "id": f"r{i}", "title": e["zh"], "orig": e["orig"], "link": e["link"], "src": e["src"],
            "ts": e["ts"], "region": e["region"], "cat": e["cat"], "sev": e["sev"],
            "place": e["place"], "geo": e["geo"], "story": e["story"], "nsrc": e["nsrc"], "track": e["track"],
        })

    quakes, q_ok = fetch_quakes()
    disasters, d_ok = fetch_gdacs()
    hazards = [h for h in quakes + disasters if h.get("ts")]
    hazards.sort(key=lambda h: h["ts"], reverse=True)
    for i, h in enumerate(hazards):
        h["id"] = f"h{i}"

    en_total = sum(1 for e in unique if e["lang"] != "zh")
    meta = {
        "updated": int(time.time() * 1000), "sources": sources, "count": len(final),
        "translate": {"status": tr_status, "done": translated, "english": en_total},
        "hazard_sources": [{"name": "USGS 地震", "ok": q_ok, "count": len(quakes)},
                           {"name": "GDACS 灾害", "ok": d_ok, "count": len(disasters)}],
    }
    body = "window.EVENTS_META = " + json.dumps(meta, ensure_ascii=False, indent=2) + ";\n"
    body += "window.EVENTS = " + json.dumps(final, ensure_ascii=False, indent=2) + ";\n"
    body += "window.HAZARDS = " + json.dumps(hazards, ensure_ascii=False, indent=2) + ";\n"
    body += "window.KEYWORDS_ZH = " + json.dumps(glossary, ensure_ascii=False) + ";\n"
    OUT.write_text(body, encoding="utf-8")
    ok_count = sum(1 for s in sources if s["ok"])
    multi = len({e["story"] for e in final if e["nsrc"] > 1})
    print(f"wrote {OUT.name}: {len(final)} events from {ok_count}/{len(FEEDS)} feeds; "
          f"translated {translated}/{en_total} ({tr_status}); multi-source stories {multi}; hazards {len(hazards)}")


if __name__ == "__main__":
    main()
