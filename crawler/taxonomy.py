"""统一分类体系 + 各站原始分类映射 + 字段解析工具。"""
from __future__ import annotations

import re

# key -> (名称, 频道)
CATEGORIES: list[tuple[str, str, str]] = [
    ("xuanhuan", "玄幻", "男生"),
    ("qihuan", "奇幻", "男生"),
    ("xianxia", "仙侠", "男生"),
    ("wuxia", "武侠", "男生"),
    ("dushi", "都市", "男生"),
    ("lishi", "历史", "男生"),
    ("junshi", "军事", "男生"),
    ("youxi", "游戏", "男生"),
    ("tiyu", "体育", "男生"),
    ("kehuan", "科幻", "男生"),
    ("xuanyi", "悬疑灵异", "男生"),
    ("qingxiaoshuo", "轻小说", "男生"),
    ("gudai-yanqing", "古代言情", "女生"),
    ("xiandai-yanqing", "现代言情", "女生"),
    ("huanxiang-yanqing", "幻想言情", "女生"),
    ("chunai", "纯爱", "女生"),
    ("yansheng", "衍生", "女生"),
    ("qita", "其他", "综合"),
]
CAT_MAP = {k: (name, ch) for k, name, ch in CATEGORIES}
CAT_ORDER = [k for k, _, _ in CATEGORIES]

# 各站规则：按顺序匹配原始分类文本（大类 + 子类拼接），先命中先用
SITE_RULES: dict[str, list[tuple[str, str]]] = {
    "qimao": [
        (r"宫闱|宅斗|古代言情|古代情缘|古言", "gudai-yanqing"),
        (r"幻想言情|幻想修真|仙侠言情|玄幻言情", "huanxiang-yanqing"),
        (r"总裁豪门|年代重生|种田经商|现代言情|婚恋|甜宠|萌宝", "xiandai-yanqing"),
        (r"衍生言情|同人", "yansheng"),
        (r"都市|高武|职场|商战", "dushi"),
        (r"武侠|仙侠", "xianxia"),
        (r"玄幻|奇幻|神豪|异能", "xuanhuan"),
        (r"历史|架空|权谋|军事|抗战|谍战", "lishi"),
        (r"科幻|末世", "kehuan"),
        (r"游戏|电竞", "youxi"),
        (r"体育", "tiyu"),
        (r"奇闻异事|悬疑|灵异|惊悚|推理", "xuanyi"),
        (r"N次元|轻小说|二次元|动漫", "qingxiaoshuo"),
        (r"文学|出版|社科|励志|少儿|经典|现实", "qita"),
    ],
    "qidian": [
        (r"玄幻|异世|东方玄幻|诸天无限|高武", "xuanhuan"),
        (r"奇幻", "qihuan"),
        (r"仙侠|修真", "xianxia"),
        (r"武侠", "wuxia"),
        (r"都市|现实", "dushi"),
        (r"历史", "lishi"),
        (r"军事", "junshi"),
        (r"游戏", "youxi"),
        (r"体育", "tiyu"),
        (r"科幻|末世", "kehuan"),
        (r"悬疑|灵异|推理", "xuanyi"),
        (r"轻小说", "qingxiaoshuo"),
        (r"短篇|诸天", "qita"),
    ],
    "ciweimao": [
        (r"纯爱|耽美|百合", "chunai"),
        (r"同人|衍生|综漫", "yansheng"),
        (r"轻小说|二次元|宅文", "qingxiaoshuo"),
        (r"玄幻|奇幻|魔幻", "xuanhuan"),
        (r"仙侠|修真|古典仙侠", "xianxia"),
        (r"武侠", "wuxia"),
        (r"都市", "dushi"),
        (r"历史|军事", "lishi"),
        (r"科幻|末世|赛博", "kehuan"),
        (r"游戏|电竞", "youxi"),
        (r"悬疑|灵异|惊悚|推理", "xuanyi"),
        (r"言情|婚恋", "xiandai-yanqing"),
    ],
    "sfacg": [
        (r"魔幻|奇幻", "qihuan"),
        (r"玄幻", "xuanhuan"),
        (r"古风", "xianxia"),
        (r"科幻", "kehuan"),
        (r"校园", "qingxiaoshuo"),
        (r"都市", "dushi"),
        (r"游戏", "youxi"),
        (r"同人", "yansheng"),
        (r"悬疑", "xuanyi"),
    ],
}

# 全局兜底规则
GLOBAL_RULES: list[tuple[str, str]] = [
    (r"纯爱|耽美|百合", "chunai"),
    (r"同人|衍生", "yansheng"),
    (r"古代言情|古言|宫斗|宅斗|种田|权谋|古风", "gudai-yanqing"),
    (r"现代言情|现言|豪门|总裁|婚恋|甜宠|年代", "xiandai-yanqing"),
    (r"幻想言情|幻言", "huanxiang-yanqing"),
    (r"玄幻|奇幻|魔幻", "xuanhuan"),
    (r"仙侠|修真", "xianxia"),
    (r"武侠", "wuxia"),
    (r"都市", "dushi"),
    (r"历史|军事", "lishi"),
    (r"科幻|末世", "kehuan"),
    (r"游戏|电竞", "youxi"),
    (r"体育", "tiyu"),
    (r"悬疑|灵异|惊悚|推理", "xuanyi"),
    (r"轻小说|二次元|动漫", "qingxiaoshuo"),
]


def map_category(site: str, raw_category: str, sub: str = "") -> tuple[str, str, str]:
    """返回 (key, 中文名, 频道)。"""
    text = f"{raw_category or ''} {sub or ''}".strip()
    for pat, key in SITE_RULES.get(site, []) + GLOBAL_RULES:
        if text and re.search(pat, text):
            name, ch = CAT_MAP[key]
            return key, name, ch
    return "qita", "其他", "综合"


def norm_status(raw: str | None) -> str:
    if not raw:
        return "未知"
    s = raw.strip()
    if re.search(r"完结|完本|已完本|completed", s, re.I):
        return "完结"
    if re.search(r"连载|未完|更新中|ongoing", s, re.I):
        return "连载"
    return "未知"


def parse_words(raw: str | int | None) -> int | None:
    """'592.87万字' / '347778字' / '3866265' -> 整数字数。"""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return int(raw)
    s = str(raw).replace(",", "").strip()
    m = re.search(r"(\d+(?:\.\d+)?)\s*万", s)
    if m:
        return int(float(m.group(1)) * 10000)
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if m:
        return int(float(m.group(1)))
    return None


def parse_date(raw: str | None) -> str | None:
    """'2026-12-24更新' / '2026/12/25 22:04:48' -> 'YYYY-MM-DD'。"""
    if not raw:
        return None
    m = re.search(r"(20\d{2})[-/年.](\d{1,2})[-/月.](\d{1,2})", str(raw))
    if not m:
        return None
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def parse_score(raw: str | float | None) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return round(float(raw), 1)
    m = re.search(r"(\d+(?:\.\d+)?)", str(raw))
    if not m:
        return None
    v = float(m.group(1))
    return round(v, 1) if 0 < v <= 10 else None
