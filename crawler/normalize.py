"""原始抓取记录 → 统一书目记录（含 AI 标注信号）。"""
from __future__ import annotations

import re

from .pinyin import initials
from .sites import REGISTRY
from .taxonomy import map_category, norm_status

# 页面文本里出现这些词 → 视为来源方明确标注了 AI 参与
_AI_LABEL_RE = re.compile(
    r"(AI\s*生成|AI\s*创作|AI\s*辅助|AI\s*写作|AI\s*续写|人工智能生成|智能生成|AIGC|由\s*AI\s*(?:创作|生成|撰写))",
    re.I,
)


def empty_ai() -> dict:
    return {"flag": "unknown", "source": "none", "confidence": 0.0, "evidence": ""}


def detect_platform_ai(rec: dict) -> dict | None:
    hay = " ".join(
        str(x or "") for x in [rec.get("title"), rec.get("synopsis"), " ".join(rec.get("tags") or []), rec.get("subcategory")]
    )
    m = _AI_LABEL_RE.search(hay)
    if not m:
        return None
    return {
        "flag": "yes",
        "source": "platform_label",
        "confidence": 1.0,
        "evidence": f"标题/标签/简介含 AI 标注词：{m.group(1)}",
    }


def normalize(raw: dict) -> dict:
    site = raw["site"]
    mod = REGISTRY.get(site)
    site_name = mod.NAME if mod else site
    cat_raw = str(raw.get("category_raw") or "").strip()
    sub_raw = str(raw.get("subcategory") or "").strip()
    cat_key, cat_name, channel = map_category(site, cat_raw, sub_raw)
    synopsis = re.sub(r"\s+", " ", str(raw.get("synopsis") or "")).strip()[:500]
    rec = {
        "id": f"{site}:{raw['bid']}",
        "site": site,
        "site_name": site_name,
        "bid": str(raw["bid"]),
        "url": raw.get("url") or "",
        "title": str(raw.get("title") or "").strip(),
        "author": str(raw.get("author") or "").strip() or "佚名",
        "category_key": cat_key,
        "category": cat_name,
        "channel": channel,
        "category_raw": cat_raw,
        "subcategory": sub_raw or cat_raw,
        "tags": sorted({t for t in ([sub_raw, cat_raw] + list(raw.get("tags") or [])) if t}),
        "status": norm_status(raw.get("status_raw")),
        "word_count": raw.get("word_count") if isinstance(raw.get("word_count"), int) else None,
        "score": raw.get("score"),
        "updated_at": raw.get("updated_at"),
        "synopsis": synopsis,
        "py": initials(str(raw.get("title") or "")),
        "ai": empty_ai(),
        "crawled_at": raw.get("crawled_at") or "",
    }
    hit = detect_platform_ai(rec)
    if hit:
        rec["ai"] = hit
    return rec
