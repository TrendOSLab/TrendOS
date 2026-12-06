#!/usr/bin/env python3
"""TrendOS 本地 Agent CLI（Seabird 同款架构）：
让本机 Claude Code / Codex / Antigravity 直接读写 TrendOS 的羊毛雷达、今日选题、对标库与文章工作台。

用法示例：
  .venv/bin/python trendos_cli.py deals --limit 10
  .venv/bin/python trendos_cli.py today --limit 10
  .venv/bin/python trendos_cli.py bench --q 副业 --limit 10
  .venv/bin/python trendos_cli.py articles
  .venv/bin/python trendos_cli.py save-article --title "标题" --platform wechat --body "正文"
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from xpulse import config, db, deals


def main() -> None:
    p = argparse.ArgumentParser(prog="trendos-cli", description="TrendOS Local Agent CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_deals = sub.add_parser("deals", help="读取羊毛空间未读高分列表 (JSON)")
    p_deals.add_argument("--limit", type=int, default=15)
    p_deals.add_argument("--q", default="")

    p_today = sub.add_parser("today", help="读取全网高分热点选题 (JSON)")
    p_today.add_argument("--limit", type=int, default=15)

    p_bench = sub.add_parser("bench", help="检索 905 条公众号爆款选题库 (JSON)")
    p_bench.add_argument("--q", default="")
    p_bench.add_argument("--limit", type=int, default=15)

    sub.add_parser("articles", help="列出文章工作台已有文章 (JSON)")

    p_save = sub.add_parser("save-article", help="将外部 Agent 写好的文章直接存入文章工作台")
    p_save.add_argument("--title", required=True)
    p_save.add_argument("--platform", default="origin", choices=["origin", "x", "wechat", "xhs", "douyin", "zhihu", "youtube"])
    p_save.add_argument("--body", default="")
    p_save.add_argument("--file", default="", help="从本地 Markdown/文本文件读取正文")
    p_save.add_argument("--date", default="", help="排期日期 YYYY-MM-DD")

    args = p.parse_args()

    if args.cmd == "deals":
        d = deals.query_deals(read=0, q=args.q)
        out = [{"id": x["id"], "source": x["source"], "rank": x["rank_score"], "title": x.get("title_zh") or x["title"], "url": x["url"]} for x in d["items"][:args.limit]]
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif args.cmd == "today":
        rows = db.q("SELECT id, source_label, score, title, url, extra FROM items WHERE status!='ignored' ORDER BY score DESC, published_at DESC LIMIT ?", (args.limit,))
        out = [{"id": r["id"], "source": r["source_label"], "score": r["score"], "title": (r.get("extra") or {}).get("zh_title") or r["title"], "url": r["url"]} for r in rows]
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif args.cmd == "bench":
        fp = config.DATA / "wechat_bench.json"
        topics = json.loads(fp.read_text(encoding="utf-8")).get("topics", []) if fp.exists() else []
        ql = args.q.strip().lower()
        hits = [t for t in topics if not ql or ql in (t.get("title", "") + " " + t.get("theme", "")).lower()]
        print(json.dumps(hits[:args.limit], ensure_ascii=False, indent=2))
    elif args.cmd == "articles":
        rows = db.q("SELECT id, title, scheduled_date, status, updated_at FROM articles ORDER BY updated_at DESC LIMIT 30")
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    elif args.cmd == "save-article":
        body = Path(args.file).read_text(encoding="utf-8") if args.file else args.body
        aid = db.exe(
            "INSERT INTO articles(item_id,title,cover,variants,prev_variants,scheduled_date,status,updated_at) VALUES('',?,'',?,'{}',?,?,?)",
            (args.title, db.dumps({args.platform: body}), args.date, "scheduled" if args.date else "draft", time.time()),
        )
        print(json.dumps({"ok": True, "id": aid, "title": args.title, "platform": args.platform}, ensure_ascii=False))


if __name__ == "__main__":
    main()
