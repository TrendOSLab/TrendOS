"""小红书选品参考（虚拟资料 / 数字商品选品库）：内置高频选品样本 + CSV/JSON 批量导入 + 小红书实时采集 + AI 带货文案。"""
from __future__ import annotations

import csv
import io
import json
import random
import time
from urllib.parse import quote

from . import config, db, llm
from .sources.cn_hot import _chrome_exe
from .sources.x_source import cdp_alive

CATEGORIES = [
    "中小学学习资料", "教学课件·教案", "考公考编", "PPT·办公模板", "考研·专升本·大学",
    "英语学习", "AI·软件工具", "简历·求职面试", "设计素材·修图", "班级管理·环创",
    "心理情感·咨询", "生活·旅行·母婴", "游戏娱乐", "其他",
]

CAT_RULES = {
    "中小学学习资料": ["小学", "初中", "高中", "语文", "数学", "三年级", "四年级", "五年级", "六年级", "小升初", "中考", "高考", "试卷", "练习题", "思维导图", "字帖", "幼小衔接"],
    "教学课件·教案": ["教案", "课件", "逐字稿", "说课", "公开课", "试讲", "听课记录", "教学设计", "希沃"],
    "考公考编": ["考公", "行测", "申论", "教资", "事业编", "公考", "国考", "省考", "公务员", "一建", "二建", "法考", "CPA", "护资"],
    "PPT·办公模板": ["ppt", "excel", "word", "模板", "表格", "财务", "述职", "汇报", "年终总结", "甘特图", "数据分析", "办公"],
    "考研·专升本·大学": ["考研", "专升本", "大学生", "论文", "毕业设计", "创新创业", "挑战杯", "互联网+", "职业生涯规划", "四六级", "选校", "择校", "保研"],
    "英语学习": ["英语", "雅思", "托福", "口语", "单词", "音标", "自然拼读", "绘本", "听力", "新概念"],
    "AI·软件工具": ["ai", "gpt", "deepseek", "claude", "提示词", "prompt", "软件", "app", "会员", "插件", "自动化", "coze", "comfyui", "工具", "源码", "飞书", "notion"],
    "简历·求职面试": ["简历", "面试", "求职", "应届生", "自我介绍", "谈薪", "作品集", "转行", "秋招", "春招"],
    "设计素材·修图": ["p图", "修图", "去路人", "去水印", "ps", "procreate", "笔刷", "字体", "海报", "logo", "素材", "滤镜", "预设", "剪映", "pr", "ae", "像素"],
    "班级管理·环创": ["手抄报", "黑板报", "环创", "班会", "评语", "班级", "幼儿园", "小报", "板报", "奖状", "主题墙"],
    "心理情感·咨询": ["scl90", "mbti", "心理", "焦虑", "抑郁", "测试", "测评", "自测", "情感", "挽回", "塔罗", "疗愈", "睡眠", "人格"],
    "生活·旅行·母婴": ["旅行", "攻略", "露营", "育儿", "母婴", "辅食", "食谱", "减肥", "健身", "穿搭", "鉴定", "手账", "收纳", "宠物", "猫咪", "拍照"],
    "游戏娱乐": ["星露谷", "游戏", "steam", "switch", "mod", "存档", "联机", "汉化", "剧本杀", "桌游", "原神", "我的世界"],
}


def categorize(title: str) -> str:
    t = (title or "").lower()
    for cat, words in CAT_RULES.items():
        if any(w in t for w in words):
            return cat
    return "其他"


SEED_PRODUCTS: list[tuple[str, str, str, str, str]] = [
    # (title, shop, category, price, sales)
    ("2026新版小学1-6年级语文数学同步练习题+单元测试卷电子版（含答案可打印）", "学霸资料屋的店", "中小学学习资料", "¥9.9", "2.3万+"),
    ("574材料包年月日立体手抄报半成品素材三年级数学小报思维导图", "糖妈手抄报的店", "班级管理·环创", "¥6.8", "1.4万+"),
    ("初高中全科思维导图高清PDF+高频错题本模板（带目录自动发货）", "清北笔记社的店", "中小学学习资料", "¥14.9", "8600+"),
    ("幼小衔接拼音描红+20以内加减法每日一练300页可打印电子版", "米粒早教的店", "中小学学习资料", "¥7.9", "1.1万+"),
    ("小学语文部编版1-6年级全套公开课PPT课件+逐字稿+教学设计", "一线名师课件的店", "教学课件·教案", "¥19.9", "9400+"),
    ("幼儿园大中小班五大领域优质公开课课件+教案+希沃白板互动游戏", "幼师百宝箱的店", "教学课件·教案", "¥15.8", "1.6万+"),
    ("初中数学全套动图演示PPT课件+重难点微课讲义（新版教材）", "数理教研室的店", "教学课件·教案", "¥24.9", "5200+"),
    ("2026国考省考行测言语+资料分析秒杀技巧思维导图+申论万能模板", "上岸公考笔记的店", "考公考编", "¥16.8", "1.8万+"),
    ("教资笔试科一科二必背简答题口诀+结构化面试逐字稿电子版", "考编冲刺营的店", "考公考编", "¥9.9", "2.1万+"),
    ("事业单位公基高频考点背诵版+时政月度汇总（拍下自动发货）", "岸边资料库的店", "考公考编", "¥12.9", "7300+"),
    ("年终总结汇报PPT模板合集200套+高质感商务图表（可编辑）", "葫芦娃ppt的店", "PPT·办公模板", "¥8.9", "3.2万+"),
    ("职场Excel数据分析实战训练营+50套财务人事自动化函数表格模板", "环球抠课堂的店", "PPT·办公模板", "¥19.9", "1.5万+"),
    ("个人年度复盘+工作周报+项目甘特图Notion/Excel全套效率模板", "效率研究所的店", "PPT·办公模板", "¥12.8", "6800+"),
    ("26/27考研1对1择校择专业指导·院校+专业咨询 了解多家考研机构区别", "研研小鲤鱼的店", "考研·专升本·大学", "¥39.9", "4100+"),
    ("大学生创新创业计划书word成品ppt成品模板挑战杯互联网+项目", "小轩素材的店", "考研·专升本·大学", "¥15.9", "1.9万+"),
    ("大学生职业生涯规划书成长赛道Word+PPT职业生涯比赛模板", "职规素材馆的店", "考研·专升本·大学", "¥12.9", "2.4万+"),
    ("本科毕业论文降重技巧+答辩PPT模板+开题报告范文合集", "学术助攻社的店", "考研·专升本·大学", "¥16.8", "1.2万+"),
    ("听说读写四合一英语课+3天直播教学+零基础音标自然拼读资料包", "Albert教英语的店", "英语学习", "¥29.9", "9800+"),
    ("雅思口语当季题库高分素材+7.5分地道表达PDF（自动发货）", "烤鸭冲分站的店", "英语学习", "¥18.8", "7600+"),
    ("小学初中英语语法顺口溜+高频1600词分级绘本音频合集", "布丁英语屋的店", "英语学习", "¥9.9", "1.3万+"),
    ("DeepSeek+豆包+即梦AI高效提示词1000条+自媒体爆款工作流合集", "AI提效工坊的店", "AI·软件工具", "¥19.9", "2.8万+"),
    ("1年会员｜深度阅读社区·自研App·可听可记 和6w+人打破信息茧房", "参考答案阅览室的店", "AI·软件工具", "¥68.0", "5400+"),
    ("Coze扣子智能体搭建保姆级教程+20个可直接复用的爆款工作流模板", "数字员工实验室的店", "AI·软件工具", "¥29.9", "8200+"),
    ("小红书自动化运营SOP+飞书多维表格爆款选题库模板（一键复制）", "增长黑客笔记的店", "AI·软件工具", "¥16.8", "1.1万+"),
    ("简历模板个人求职大学生无经验应届生面试word电子版简历999套", "小轩素材的店", "简历·求职面试", "¥5.9", "4.6万+"),
    ("大厂产品/运营/程序员面试高频100问+STAR法则话术拆解电子版", "offer收割机的店", "简历·求职面试", "¥19.9", "9100+"),
    ("HR一对一简历精修+求职定位优化（24小时内交付可改3次）", "资深HR安娜的店", "简历·求职面试", "¥88.0", "3200+"),
    ("P掉路人P图去多余人消除游客杂物物品ps修图去掉陌生人换背景杂乱", "糖果P图大神的店", "设计素材·修图", "¥5.0", "5.1万+"),
    ("一个灼的Ps与procreate铅笔笔刷3.0各32个｜购后通过短信发送链接", "一个灼的的店", "设计素材·修图", "¥18.0", "1.7万+"),
    ("【98元套餐】像素蛋糕AI修图250张+商业精修肤质统一预设包", "像素摄影的店", "设计素材·修图", "¥98.0", "4300+"),
    ("小红书爆款封面PSD/美图秀秀模板300套+高点击率标题字体包", "爆款视觉馆的店", "设计素材·修图", "¥12.9", "2.2万+"),
    ("30城市 中英双语 旅行记系列立体手抄报旅游手抄报模板", "佳佳影像设计的店", "班级管理·环创", "¥8.8", "1.3万+"),
    ("国庆节/清明/端午手抄报小学生校园主题手抄报模版大全线稿可打印", "千变万画diy的店", "班级管理·环创", "¥6.9", "2.7万+"),
    ("班主任期末学生评语1000条+家长会PPT+主题班会全套方案", "暖心班主任的店", "班级管理·环创", "¥11.8", "1.5万+"),
    ("SCL90心理健康测试·焦虑抑郁·自动发货不发快递留意客服聊天窗口", "身心疗愈心理研究院的店", "心理情感·咨询", "¥3.9", "6.8万+"),
    ("MBTI16人格正版链接，免费出结果·拍下即测，可重复测试含职业报告", "测测你的心的店", "心理情感·咨询", "¥4.9", "4.9万+"),
    ("亲密关系依恋类型测评+情绪内耗自救指南电子书（自动发货）", "心灵栖息地的店", "心理情感·咨询", "¥9.9", "1.2万+"),
    ("国检鉴定师小北在线鉴定：翡翠和田玉（鉴定真假+估价）9.9/件", "鉴定师小北的店", "生活·旅行·母婴", "¥9.9", "3.4万+"),
    ("全国50城自由行懒人避坑攻略PDF+行程预算Excel表（含美食地图）", "阿狸爱旅行的店", "生活·旅行·母婴", "¥12.9", "1.6万+"),
    ("28天科学减脂食谱+外食点餐红黑榜+懒人备餐清单PDF电子版", "轻食生活家的店", "生活·旅行·母婴", "¥9.9", "2.1万+"),
    ("6-36个月宝宝辅食安排表+过敏排查记录+营养食谱电子版", "暖暖妈咪屋的店", "生活·旅行·母婴", "¥11.9", "1.4万+"),
    ("星露谷物语1.6.15新版 支持联机 中文苹果iOS/安卓平板华为鸿蒙", "宝藏游戏推荐的店", "游戏娱乐", "¥12.8", "2.9万+"),
    ("模拟人生4全DLC整合包+捏脸美化MOD合集（Mac/Win一键安装教程）", "游戏补给站的店", "游戏娱乐", "¥19.9", "1.1万+"),
    ("【自动发货】网友红领巾题本精华整理的完整版（非市面上东拼西凑）", "你拌拌如意的店", "其他", "¥9.9", "8900+"),
]


def ensure_seeded() -> None:
    cnt = db.one("SELECT COUNT(*) n FROM products")["n"]
    if cnt > 0:
        return
    now = time.time()
    for i, (title, shop, cat, price, sales) in enumerate(SEED_PRODUCTS):
        url = f"https://www.xiaohongshu.com/search_result?keyword={quote(title[:24])}"
        db.exe(
            "INSERT INTO products(title,shop,category,price,sales,url,created_at) VALUES(?,?,?,?,?,?,?)",
            (title, shop, cat, price, sales, url, now - i * 60),
        )


def list_products(cat: str = "", q: str = "", page: int = 1, limit: int = 60) -> dict:
    ensure_seeded()
    where, args = ["1=1"], []
    if cat:
        where.append("category=?"); args.append(cat)
    if q:
        where.append("(title LIKE ? OR shop LIKE ? OR category LIKE ?)"); args += [f"%{q}%"] * 3
    total = db.one(f"SELECT COUNT(*) n FROM products WHERE {' AND '.join(where)}", args)["n"]
    offset = max(0, (page - 1) * limit)
    items = db.q(
        f"SELECT * FROM products WHERE {' AND '.join(where)} ORDER BY id DESC LIMIT ? OFFSET ?",
        (*args, limit, offset),
    )
    cats_raw = {r["category"]: r["n"] for r in db.q("SELECT category, COUNT(*) n FROM products GROUP BY category")}
    all_total = sum(cats_raw.values())
    cats = [{"name": c, "count": cats_raw.get(c, 0)} for c in CATEGORIES if cats_raw.get(c, 0) > 0]
    for k, v in cats_raw.items():
        if k not in CATEGORIES:
            cats.append({"name": k, "count": v})
    return {"total": total, "all_total": all_total, "page": page, "limit": limit, "categories": cats, "items": items}


def import_bulk(raw: str) -> int:
    """支持 JSON 数组或 CSV/TSV 文本批量导入选品（兼容 10000+ 条大选品表）。"""
    raw = (raw or "").strip()
    if not raw:
        return 0
    rows: list[tuple] = []
    now = time.time()
    if raw.startswith("["):
        arr = json.loads(raw)
        for o in arr:
            title = (o.get("title") or o.get("name") or o.get("商品名称") or "").strip()
            if not title:
                continue
            shop = (o.get("shop") or o.get("店铺") or o.get("店铺名") or "").strip()
            cat = (o.get("category") or o.get("类目") or "").strip() or categorize(title)
            price = str(o.get("price") or o.get("价格") or "")
            sales = str(o.get("sales") or o.get("销量") or "")
            url = (o.get("url") or o.get("链接") or f"https://www.xiaohongshu.com/search_result?keyword={quote(title[:24])}").strip()
            rows.append((title, shop, cat, price, sales, url, now))
    else:
        dialect = "excel-tab" if "\t" in raw.splitlines()[0] else "excel"
        reader = csv.reader(io.StringIO(raw), dialect=dialect)
        for idx, r in enumerate(reader):
            if not r or not r[0].strip():
                continue
            if idx == 0 and any(h in r[0] for h in ("商品", "标题", "title", "name")):
                continue
            title = r[0].strip()
            shop = r[1].strip() if len(r) > 1 else ""
            cat = (r[2].strip() if len(r) > 2 else "") or categorize(title)
            price = r[3].strip() if len(r) > 3 else ""
            sales = r[4].strip() if len(r) > 4 else ""
            url = (r[5].strip() if len(r) > 5 and r[5].strip() else f"https://www.xiaohongshu.com/search_result?keyword={quote(title[:24])}")
            rows.append((title, shop, cat, price, sales, url, now))
    added = 0
    for row in rows:
        ex = db.one("SELECT id FROM products WHERE title=?", (row[0],))
        if not ex:
            db.exe("INSERT INTO products(title,shop,category,price,sales,url,created_at) VALUES(?,?,?,?,?,?,?)", row)
            added += 1
    return added


async def crawl_xhs_products(keyword: str, category: str = "") -> int:
    """用 9222 Chrome（或直连无头 Chrome）按关键词采集小红书真实选品笔记/店铺入库。"""
    from playwright.async_api import async_playwright

    url = config.get()["x"]["cdp_url"]
    use_cdp = await cdp_alive(url)
    notes = []
    async with async_playwright() as p:
        if use_cdp:
            b = await p.chromium.connect_over_cdp(url)
            ctx = b.contexts[0]
            page = await ctx.new_page()
        else:
            exe = _chrome_exe()
            kw = {"headless": True, "args": ["--no-proxy-server"]}
            if exe:
                kw["executable_path"] = exe
            b = await p.chromium.launch(**kw)
            ctx = await b.new_context(user_agent=config.UA, viewport={"width": 1440, "height": 900})
            page = await ctx.new_page()
        try:
            target = f"https://www.xiaohongshu.com/search_result?keyword={quote(keyword)}&source=web_search_result_notes"
            await page.goto(target, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(random.randint(3000, 4500))
            await page.mouse.wheel(0, 1800)
            await page.wait_for_timeout(1800)
            notes = await page.evaluate("""() => [...document.querySelectorAll('section.note-item')].map(s => {
                const a = s.querySelector('a.cover') || s.querySelector('a[href*="/explore/"]');
                const t = s.querySelector('.title span, .title, a.title');
                const au = s.querySelector('.author .name, .name');
                const like = s.querySelector('.like-wrapper .count, .count');
                return {href: a ? a.href : '', title: t ? t.innerText : '',
                        shop: au ? au.innerText : '', sales: like ? like.innerText + '赞' : ''};
            })""")
        finally:
            await page.close()
            if not use_cdp:
                await b.close()
    added = 0
    now = time.time()
    for n in notes:
        title = (n.get("title") or "").strip()
        if not title:
            continue
        if db.one("SELECT id FROM products WHERE title=?", (title,)):
            continue
        cat = category or categorize(title)
        db.exe(
            "INSERT INTO products(title,shop,category,price,sales,url,created_at) VALUES(?,?,?,?,?,?,?)",
            (title, n.get("shop") or "小红书博主", cat, "", n.get("sales") or "", n.get("href") or "", now),
        )
        added += 1
    return added


async def gen_promo_copy(pid: int) -> dict:
    p = db.one("SELECT * FROM products WHERE id=?", (pid,))
    if not p:
        raise KeyError(pid)
    if not llm.configured():
        t = p["title"]
        cat = p["category"]
        return {
            "xhs_title": f"🔥整理了三天！{t[:14]}太香了",
            "xhs_body": f"姐妹们/同学们，千万别再花冤枉钱自己到处找了😭\n\n我把【{t}】全部整理成高清可编辑电子版了👇\n✅ 内容全、直接套用省下至少 10 小时\n✅ 手机/电脑/平板都能打开，支持打印\n✅ 适合人群：{cat}刚需党\n\n需要的直接在左下角店铺自取，或者评论区扣「1」我踢你！\n\n#{cat.replace('·', ' #')} #虚拟资料 #宝藏店铺 #干货分享",
            "comment_hook": "已整理好放橱窗啦，拍下自动发网盘链接，不用等客服～",
            "product_idea": f"可拆分成「基础版 {p['price'] or '¥9.9'} 引流 + 全套升级版 ¥29.9 + 1对1 定制服务 ¥99」三阶梯定价。",
            "_fallback": True,
        }
    prompt = f"""你是一名小红书虚拟资料变现操盘手。针对下面这个选品，写一套可直接开卖的变现方案：
商品：{p['title']}
类目：{p['category']}
参考店铺：{p['shop']}
价格：{p['price']}  销量：{p['sales']}

输出 JSON：
{{
 "xhs_title": "高点击率小红书带货标题（<=20字，含emoji）",
 "xhs_body": "小红书种草变现正文（痛点+卖点分点+行动引导+6个#标签）",
 "comment_hook": "评论区置顶引流/自动发货话术",
 "product_idea": "差异化打包与定价阶梯建议（2-3句话）"
}}"""
    raw = await llm.chat([{"role": "user", "content": prompt}])
    return llm.parse_json(raw)
