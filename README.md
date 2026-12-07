中文 | [English](README_EN.md)

# TrendOS · 本地自媒体全链路创作操作系统

> **发现 · 判断 · 创作** —— 一套纯本地运行、免云端订阅、开箱即用的个人自媒体内容操作系统。
>
> 聚合全网实时热榜、AI 提示词画廊、845 张电影导演美学卡、124 张视频分镜动效配方、全球 Agent Skill 榜单、官方流量扶持标签，和一页 8 步暴力创作流水线。
>
> *Local-first creator OS for Chinese social media: trends, prompts, film aesthetics, storyboards, and an 8-step creation pipeline — all running on your own machine.*

![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)
![Local First](https://img.shields.io/badge/Local--First-No%20Cloud%20Required-orange.svg)
![Platform](https://img.shields.io/badge/macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)

---

## 📹 介绍视频

<video src="https://raw.githubusercontent.com/TrendOSLab/TrendOS/main/docs/trendos-intro.mp4" controls poster="https://raw.githubusercontent.com/TrendOSLab/TrendOS/main/docs/intro-poster.jpg"></video>

[▶ 观看介绍视频（69 秒，中文旁白）](https://github.com/TrendOSLab/TrendOS/blob/main/docs/trendos-intro.mp4)

---
## 这是什么？

TrendOS 是给**一个人做自媒体**准备的工作台，不是又一个资讯聚合器。

每天打开它，10 分钟就能走完一条完整链路：

**挑选题 → 查热度 → 定角度 → 出大纲 → 写正文 → 去 AI 味 → 做封面 → 按平台排版 → 进草稿箱待发。**

- **选题不再靠刷手机碰运气**：17 个平台热榜、913 个公众号对标、905 个爆款话题，一处看完。
- **审美不再靠临场发挥**：845 张导演美学卡、124 张分镜配方、900+ 提示词画廊，都是拿来就能用的现成配方。
- **创作不再从空白文档开始**：8 步流水线一页跑完，标题、大纲、正文、封面、排版一次成型。
- **数据不离开你的电脑**：选题、草稿、API Key、收藏只存在本机 SQLite，不经过任何第三方服务器。

适合：公众号 / 小红书 / 抖音 / B 站 / 视频号创作者、独立内容工作者、想把 AI 变成日常生产力而不是玩具的人。

---

## ✨ 核心功能全景

| 模块 | 亮点能力 | 是否需要 API Key |
| :--- | :--- | :---: |
| **⚡ 首页 10 分钟出片向导** | 3 步极简工作台：`挑今日必做 3 题` → `8 步流水线一页出稿` → `抄官方流量标签直发` | 浏览免 Key |
| **🔥 灵感中心 · 17 平台全网热榜** | 微博 / 知乎 / 抖音 / B站 / 百度 / 36氪 / 虎嗅 / 少数派 / IT之家 / 掘金 / GitHub 等 17 平台实时热榜 + 闪念池 | **免 Key 可用** |
| **❝ AI 提示词画廊（900+）** | 聚合多源高审美图片 & 视频提示词，真瀑布流展示、按 18 题材与模型筛选、**AI 一键换主体改写 + 译成中文** | **画廊免 Key** |
| **🎞️ 导演美学卡组（845 张）** | 38 套实拍大片样片 + 实时电影监视器 + 16 种情绪自动发 4 张牌（镜头 / 胶片 / 5 色调色板 / 配乐）+ 支持撤销换牌 | **免 Key 可用** |
| **🎬 视频分镜动效专栏（124 卡）** | 124 张中文产品宣传片分镜配方 + 150 个 MP4 动效悬停预览 + 导演意图拆解 + 一键复制分镜指令 | **免 Key 可用** |
| **🏷️ 自媒体流量标签与官方活动** | 实时同步小红书 / 抖音 / 豆包官方流量扶持活动与话题标签，支持跨活动「🛒 组合篮」一键复制 | **免 Key 可用** |
| **🧩 Agent Skill 技能雷达（120）** | 直连 `skills.sh` 全球热榜，附 GitHub 作者头像、8 周安装趋势折线图与一行 `npx skills add` 安装命令 | **免 Key 可用** |
| **✈️ TG 频道与机器人专栏（470+）** | 聚合热门 Telegram 频道、群组与实用机器人，支持搜索、一键复制 `@用户名` 与直达 `t.me` | **免 Key 可用** |
| **🔥 8 步一页暴力创作流水线** | 标题诊断 → AI 出大纲 → 多平台正文 → 一键去 AI 味 → AI 封面 → 小红书多图 PNG → 公众号排版 → 推草稿箱 | 需配置任意模型 Key |
| **👥 913 对标公众号 + 905 爆款库** | 内置真实公众号赛道对标库与 10 万+ 爆款标题套路库，带发文量可视化条与一键写同赛道 | **浏览免 Key** |
| **⭐ 个人收藏导航** | 一句话讲清每个宝藏网站「干嘛用的」+ 核心亮点标签，支持随时自定义增删并持久化到本地 SQLite | **免 Key 可用** |
| **🎨 6 套精选主题自由切换** | `清爽云白` / `暖杏纸感` / `翡翠松林` / `黑金流光` / `全息深空` / `极夜紫曜` 一键切换，极速流畅 | **免 Key 可用** |

> 以上 845 / 124 / 913 / 905 均为仓库内置静态库的实测条数（`data/lookbook.json`、`data/shotcraft.json`、`data/wechat_bench.json`），热榜、提示词、Skill 榜与官方活动为联网实时拉取，条数随时间变化。

---

## 🚀 30 秒极速启动

前置要求：**Python 3.10+**（Windows 需先装 Python 并勾选 Add to PATH）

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
双击运行 start.bat
```

启动后自动打开浏览器访问 **`http://127.0.0.1:8787`**。

首次进入空库时，点击首页顶部 **`⚡ 一键初始化全部公开数据`**，约 10 秒即可免 Key 拉齐全部提示词、Skill 榜、官方流量标签与 TG 频道！

> `start.sh` / `start.bat` 会自动创建 `.venv` 并安装依赖；端口可用 `XPULSE_PORT` 环境变量修改，默认 `8787`。

---

## 🤖 配置 AI 模型（解锁写作、去 AI 味、提示词改写与生图）

点击左下角 **「✨ 模型与设置」**，内置开箱即用预设，填入任意一个即可：

- **完全免费 / 离线**：**Ollama 本机大模型**（`http://127.0.0.1:11434/v1`）、**智谱 CogView / GLM-4-Flash**（含免费额度）、**硅基流动 SiliconFlow**（Kolors 免费中文生图）
- **高性价比云端**：**DeepSeek 官方 API**、**阿里云通义万相 DashScope**、**火山方舟即梦 / 豆包**、任意 **OpenAI 兼容 / NewAPI 中转站**

也可以复制 `.env.example` 为 `.env` 填写（见下方模板），或直接在 Web 界面可视化配置并测试连通性。

---

## 📁 项目结构

```text
TrendOS/
├── xpulse/           # FastAPI 后端：热榜 / 提示词 / Skill / 标签抓取与 AI 创作流水线
├── web/              # 零构建纯原生前端（HTML / CSS / JS，6 套主题 + 极速懒加载）
├── warroom/          # 全球新闻战情室（世界地图 + 事件时间线）
├── vendor/           # 第三方 Skill 集成（含微信数据看板，见下方致谢）
├── workflows/        # 工作流说明
├── trendos_cli.py    # 命令行入口
├── data/             # 内置公共只读静态库
│   ├── lookbook.json      # 845 张导演美学卡
│   ├── shotcraft.json     # 124 张分镜配方
│   └── wechat_bench.json  # 913 对标公众号 + 905 爆款话题
│                          # 个人运行库 xpulse.db、缓存、媒体与密钥
│                          # 均已由 .gitignore 严格隔离，不会进入仓库
├── start.sh          # macOS / Linux 一键建环境并启动
├── start.bat         # Windows 双击一键启动
├── requirements.txt  # Python 精简依赖清单
└── .env.example      # 可选环境变量模板
```

技术栈：Python + FastAPI + Uvicorn 后端，零构建原生前端，SQLite 本地存储。

---

## 🛡️ 隐私与开源声明

- **100% 本地优先**：所有个人选题、文章草稿、API Key 与收藏均仅保存在本机 SQLite（`data/xpulse.db`）中，不经过任何第三方中转服务器。
- **密钥不进仓库**：`.env`、本机 Chrome 配置（`data/chrome-profile/`）、个人媒体与输出（`data/media/`、`data/output/`）、运行库（`data/xpulse.db*`）均已在 `.gitignore` 中排除；请勿手动提交这些文件。
- **合规使用**：所有外部公开内容（热榜、提示词、Skill 榜、公开标签与参考站）均仅作个人学习、效率导航与创作灵感辅助，请遵守各原站服务条款；转载引用请注明原作者与出处。
- 本项目基于 [MIT License](LICENSE) 开源，欢迎 Star、Fork 与 PR！

---

## 🤝 参与贡献

1. Fork 本仓库，新建分支做你的改动
2. 本地跑通 `bash start.sh`，确认首页与流水线正常
3. 提交 PR，写清改了什么、为什么改、怎么验证

Issue 欢迎报 Bug、提功能建议、贴你用 TrendOS 出片的截图与流程。

## 🙏 致谢

- `skills.sh` 全球 Agent Skill 榜单
- [H1088880/wechat-data-dashboard](https://github.com/H1088880/wechat-data-dashboard) 微信数据看板 Skill（`vendor/` 内集成）
- TopoJSON / D3.js（`warroom/` 世界地图）
- 以及所有被收录的提示词、美学卡与分镜配方的原作者们

---

**如果你每天也在为“写什么、怎么写、怎么火”发愁，Star 一下，今晚就用它出第一篇。**
