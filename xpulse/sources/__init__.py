from . import cn_hot, tech, x_source

# name -> (label, icon, group, fetcher, is_x)
SOURCES = {
    "x_watch": ("X 监控池", "𝕏", "x", x_source.x_watch, True),
    "x_search": ("X 全网黑马", "𝕏", "x", x_source.x_search, True),
    "douyin_hot": ("抖音热榜", "🎵", "cn", cn_hot.douyin_hot, False),
    "zhihu_hot": ("知乎热榜", "知", "cn", cn_hot.zhihu_hot, False),
    "weibo_hot": ("微博热搜", "🔥", "cn", cn_hot.weibo_hot, False),
    "bili_hot": ("B站热门", "📺", "cn", cn_hot.bili_hot, False),
    "xhs_hot": ("小红书热门", "📕", "cn", cn_hot.xhs_hot, False),
    "github_trending": ("GitHub 热榜", "⭐", "tech", tech.github_trending, False),
    "github_new": ("GitHub 蓝海新星", "💎", "tech", tech.github_new, False),
    "hn_front": ("Hacker News", "🟧", "tech", tech.hn_front, False),
    "show_hn": ("Show HN", "🛠", "tech", tech.show_hn, False),
    "reddit_ai": ("Reddit 高RPM", "👽", "tech", tech.reddit_ai, False),
    "producthunt": ("Product Hunt", "🚀", "tech", tech.producthunt, False),
    "rss": ("RSS 订阅", "📰", "tech", tech.rss, False),
}

# 一键扫爆款 预设
PRESETS = {
    "all": ("⚡ 全部扫一遍", list(SOURCES)),
    "x": ("𝕏 X 推文", ["x_watch", "x_search"]),
    "github": ("💎 GitHub 蓝海新星", ["github_new", "github_trending"]),
    "cn": ("🔥 站外热榜", ["douyin_hot", "zhihu_hot", "weibo_hot", "bili_hot", "xhs_hot"]),
    "rpm": ("🌎 欧美高 RPM", ["reddit_ai", "producthunt", "hn_front", "show_hn"]),
    "tech": ("🛠 AI & 开源", ["github_trending", "github_new", "hn_front", "show_hn", "rss"]),
}
