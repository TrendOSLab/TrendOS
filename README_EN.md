[中文](README.md) | English

# TrendOS · Local-First Creator OS for Chinese Social Media

> **Discover · Judge · Create** — a personal content-creation operating system that runs entirely locally, with no cloud subscription, ready out of the box.
>
> It brings together real-time hot lists from across the web, an AI prompt gallery, 845 film-director aesthetics cards, 124 video storyboard motion recipes, a global Agent Skill leaderboard, official traffic-boost tags, and a one-page 8-step creation pipeline.

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)
![Local First](https://img.shields.io/badge/Local--First-No%20Cloud%20Required-orange.svg)
![Platform](https://img.shields.io/badge/macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)

---

## 📹 Intro Video

<video src="https://raw.githubusercontent.com/TrendOSLab/TrendOS/main/docs/trendos-intro.mp4" controls poster="https://raw.githubusercontent.com/TrendOSLab/TrendOS/main/docs/intro-poster.jpg"></video>

[▶ Watch the intro video (69 seconds, narration in Chinese)](https://github.com/TrendOSLab/TrendOS/blob/main/docs/trendos-intro.mp4)

---

## What Is This?

TrendOS is a workbench built for **one person doing social media** — not just another news aggregator.

Open it each day and you can walk a complete chain in 10 minutes:

**Pick topics → Check the heat → Set the angle → Draft an outline → Write the post → Remove the AI flavour → Make a cover → Lay out for each platform → Send to the drafts box.**

- **Topics no longer depend on luck from scrolling your phone**: hot lists from 17 platforms, 913 benchmark accounts, and 905 trending topics, all in one place.
- **Taste no longer depends on improvisation**: 845 director aesthetics cards, 124 storyboard recipes, and a 900+ prompt gallery — ready-made recipes you can use as-is.
- **Creation no longer starts from a blank document**: the 8-step pipeline runs on one page — title, outline, body, cover, and layout in a single pass.
- **Your data never leaves your computer**: topics, drafts, API keys, and favourites live only in a local SQLite database, with no third-party server in between.

For: WeChat Official Accounts / Xiaohongshu / Douyin / Bilibili / WeChat Channels creators, independent content workers, and anyone who wants AI to be everyday productive power rather than a toy.

---

## ✨ Feature Overview

| Module | Highlights | API Key Needed? |
| :--- | :--- | :---: |
| **⚡ 10-Minute Home Guide** | 3-step minimal workbench: `Pick today's 3 must-do topics` → `8-step pipeline, one page to a draft` → `Copy official traffic tags and publish` | No key to browse |
| **🔥 Inspiration Centre · Hot Lists from 17 Platforms** | Real-time hot lists from Weibo / Zhihu / Douyin / Bilibili / Baidu / 36Kr / Huxiu / SSPAI / IT Home / Juejin / GitHub and 17 platforms in total + a flash-idea pool | **No key needed** |
| **❝ AI Prompt Gallery (900+)** | High-aesthetics image & video prompts from multiple sources, true waterfall layout, filter by 18 topics and model, **one-click AI rewrite with a new subject + translate to Chinese** | **Gallery needs no key** |
| **🎞️ Director Aesthetics Cards (845)** | 38 sets of real blockbuster stills + a live cinema monitor + 16 moods that auto-deal 4 cards each (shot / film stock / 5-colour palette / music) + undo and re-deal | **No key needed** |
| **🎬 Video Storyboard Motion Column (124 cards)** | 124 Chinese product-promo storyboard recipes + 150 MP4 motion hover previews + director-intent breakdowns + one-click copy of storyboard instructions | **No key needed** |
| **🏷️ Traffic Tags & Official Campaigns** | Real-time sync of official traffic-boost campaigns and topic tags from Xiaohongshu / Douyin / Doubao, with a cross-campaign `🛒 basket` to copy in one click | **No key needed** |
| **🧩 Agent Skill Radar (120)** | Directly connected to the global `skills.sh` leaderboard, with GitHub author avatars, 8-week install-trend sparklines, and a one-line `npx skills add` install command | **No key needed** |
| **✈️ Telegram Channels & Bots (470+)** | Curated popular Telegram channels, groups, and practical bots, with search, one-click copy of `@username`, and direct `t.me` links | **No key needed** |
| **🔥 8-Step One-Page Creation Pipeline** | Title diagnosis → AI outline → multi-platform body → one-click de-AI-flavour → AI cover → Xiaohongshu multi-image PNGs → Official Account layout → push to drafts | Any model key required |
| **👥 913 Benchmark Accounts + 905 Hot-Topic Library** | A built-in library of real benchmark accounts by niche plus a 100,000+ viral-headline pattern library, with posting-volume bars and one-click write-in-the-same-niche | **No key to browse** |
| **⭐ Personal Favourites Navigation** | One sentence per treasure site explaining what it is for + key highlight tags, with add / delete any time, persisted to local SQLite | **No key needed** |
| **🎨 6 Curated Themes, Switch Freely** | `Fresh Cloud White` / `Warm Apricot Paper` / `Jade Pine Forest` / `Black Gold Flow` / `Holographic Deep Space` / `Polar Night Purple` — one click, fast and smooth | **No key needed** |

> The counts 845 / 124 / 913 / 905 are the measured sizes of the built-in static libraries (`data/lookbook.json`, `data/shotcraft.json`, `data/wechat_bench.json`). Hot lists, prompts, the Skill leaderboard, and official campaigns are fetched live, so their counts change over time.

---

## 🚀 30-Second Quick Start

Requirements: **Python 3.10+** (on Windows, install Python first and tick "Add to PATH")

### macOS / Linux

```bash
git clone https://github.com/TrendOSLab/TrendOS.git
cd TrendOS
bash start.sh
```

### Windows

```bat
git clone https://github.com/TrendOSLab/TrendOS.git
cd TrendOS
Double-click start.bat
```

After starting, the browser opens automatically at **`http://127.0.0.1:8787`**.

On your first visit with an empty library, click **`⚡ Initialize all public data in one click`** at the top of the home page — in about 10 seconds, and with no key, it pulls in all prompts, the Skill leaderboard, official traffic tags, and Telegram channels!

> `start.sh` / `start.bat` automatically create a `.venv` and install dependencies; change the port with the `XPULSE_PORT` environment variable (default `8787`).

---

## 🤖 Configure an AI Model (unlocks writing, de-AI-flavour, prompt rewriting, and image generation)

Click **"✨ Models & Settings"** in the bottom-left corner. Built-in presets are ready out of the box — fill in any one of them:

- **Completely free / offline**: **Ollama local models** (`http://127.0.0.1:11434/v1`), **Zhipu CogView / GLM-4-Flash** (includes free quota), **SiliconFlow** (Kolors free Chinese image generation)
- **Good-value cloud**: **DeepSeek official API**, **Alibaba DashScope (Tongyi Wanxiang)**, **Volcengine Ark (Jimeng / Doubao)**, or any **OpenAI-compatible / NewAPI relay**

You can also copy `.env.example` to `.env` and fill it in (see the template below), or configure and test connectivity visually in the web UI.

---

## 📁 Project Structure

```text
TrendOS/
├── xpulse/           # FastAPI backend: hot lists / prompts / Skills / tag fetching and the AI creation pipeline
├── web/              # Zero-build pure native frontend (HTML / CSS / JS, 6 themes + fast lazy loading)
├── warroom/          # Global news war room (world map + event timeline)
├── vendor/           # Third-party Skill integrations (incl. the WeChat data dashboard, see Acknowledgements)
├── workflows/        # Workflow notes
├── trendos_cli.py    # Command-line entry point
├── data/             # Built-in public read-only static libraries
│   ├── lookbook.json      # 845 director aesthetics cards
│   ├── shotcraft.json     # 124 storyboard recipes
│   └── wechat_bench.json  # 913 benchmark accounts + 905 hot topics
│                          # Personal runtime DB xpulse.db, caches, media and keys
│                          # are strictly excluded by .gitignore and never enter the repo
├── start.sh          # macOS / Linux one-click environment setup and start
├── start.bat         # Windows double-click start
├── requirements.txt  # Minimal Python dependency list
└── .env.example      # Optional environment variable template
```

Tech stack: Python + FastAPI + Uvicorn backend, zero-build native frontend, SQLite local storage.

---

## 🛡️ Privacy & Open-Source Statement

- **100% local-first**: all personal topics, article drafts, API keys, and favourites are stored only in the local SQLite database (`data/xpulse.db`) — they never pass through any third-party relay server.
- **Keys never enter the repo**: `.env`, the local Chrome profile (`data/chrome-profile/`), personal media and output (`data/media/`, `data/output/`), and the runtime database (`data/xpulse.db*`) are all excluded in `.gitignore`; do not commit these files manually.
- **Fair use**: all external public content (hot lists, prompts, Skill leaderboard, public tags, and reference sites) is for personal learning, efficiency navigation, and creative inspiration only — please follow each source site's terms of service; credit the original author and source when republishing or quoting.
- This project is open source under the [MIT License](LICENSE). Stars, forks, and PRs are welcome!

---

## 🤝 Contributing

1. Fork this repo and create a branch for your change
2. Run `bash start.sh` locally and confirm the home page and pipeline work
3. Open a PR describing what you changed, why, and how you verified it

Issues are welcome for bug reports, feature suggestions, and screenshots / workflows of what you made with TrendOS.

## 🙏 Acknowledgements

- `skills.sh` global Agent Skill leaderboard
- [H1088880/wechat-data-dashboard](https://github.com/H1088880/wechat-data-dashboard) WeChat data dashboard Skill (integrated under `vendor/`)
- TopoJSON / D3.js (the `warroom/` world map)
- And all the original authors of the prompts, aesthetics cards, and storyboard recipes included here

---

**If you also worry every day about "what to write, how to write it, and how to get it seen" — star it, and publish your first piece with it tonight.**
