"""起点中文网移动端（m.qidian.com）——榜单页与详情页均为服务端渲染。"""
from __future__ import annotations

import re

from ..taxonomy import parse_date, parse_words
from .common import clean_text, first_group, og_description, og_meta

KEY = "qidian"
NAME = "起点中文网"
HOME = "https://m.qidian.com"

RANKS = [
    ("yuepiao", "月票榜"),
    ("hotsales", "畅销榜"),
    ("readindex", "阅读榜"),
    ("rec", "推荐榜"),
    ("update", "更新榜"),
    ("sign", "签约榜"),
    ("newbook", "新书榜"),
    ("newfans", "书友榜"),
]

_ITEM_RE = re.compile(r'<a[^>]+href="//m\.qidian\.com/book/(\d+)/"[\s\S]*?</a>')


def targets(client, max_pages: int) -> list[str]:
    return [f"{HOME}/rank/{slug}/" for slug, _ in RANKS]


def parse_list(html: str, url: str) -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for m in _ITEM_RE.finditer(html):
        bid, block = m.group(1), m.group(0)
        if bid in seen:
            continue
        title = clean_text(first_group(r"<h2[^>]*>([^<]+)</h2>", block, default=""))
        if not title:
            title = clean_text(first_group(r'<img[^>]+alt="([^"]+)在线阅读"', block, default=""))
        sub = clean_text(first_group(r'<p class="_subTitle_[^"]*">([\s\S]*?)</p>', block, default=""))
        if not title:
            continue
        parts = [p.strip() for p in sub.replace("·", "|").split("|") if p.strip()]
        author = parts[0] if parts else ""
        category = parts[1] if len(parts) > 1 else ""
        words = parse_words(parts[2]) if len(parts) > 2 else None
        desc = clean_text(first_group(r'<p class="_bookDesc_[^"]*">([\s\S]*?)</p>', block, default=""))
        seen.add(bid)
        out.append(
            {
                "bid": bid,
                "title": title,
                "author": author,
                "url": f"https://m.qidian.com/book/{bid}/",
                "category_raw": category,
                "subcategory": "",
                "status_raw": "",
                "word_count": words,
                "updated_at": None,
                "synopsis": desc,
                "tags": [],
                "score": None,
            }
        )
    return out


def detail_url(raw: dict) -> str | None:
    return f"{HOME}/book/{raw['bid']}/"


def parse_detail(html: str, raw: dict) -> dict:
    meta = og_meta(html)
    out = {
        "subcategory": meta.get("og:novel:category") or raw.get("subcategory") or "",
        "status_raw": meta.get("og:novel:status") or "",
        "updated_at": parse_date(meta.get("og:novel:update_time")),
        "synopsis": og_description(html),
    }
    m = re.search(r"([\d.]+)\s*万字", html)
    if m:
        out["word_count"] = parse_words(m.group(1) + "万字")
    author = meta.get("og:novel:author")
    if author:
        out["author"] = author
    return out
