"""SF轻小说（book.sfacg.com）——书库列表为服务端渲染。

每个条目由相邻两个 <li> 组成：封面 li(Conjunction) + 信息 li，信息 li 里含作者/评分/分类/日期/字数/简介。
"""
from __future__ import annotations

import re

from ..taxonomy import parse_date, parse_score, parse_words
from .common import clean_text, first_group, og_description, og_meta

KEY = "sfacg"
NAME = "SF轻小说"
HOME = "https://book.sfacg.com"

TIDS = {21: "魔幻", 22: "玄幻", 23: "古风", 24: "科幻", 25: "校园", 26: "都市", 27: "游戏", 28: "同人", 29: "悬疑"}
LIST_URL = "https://book.sfacg.com/List/default.aspx?tid={tid}&PageIndex={page}"

_CHUNK_RE = re.compile(r'<li class="Conjunction">[\s\S]*?(?=<li class="Conjunction">|</ul>)')


def targets(client, max_pages: int) -> list[str]:
    urls = []
    for p in range(1, max_pages + 1):
        urls.append(f"https://book.sfacg.com/List/default.aspx?PageIndex={p}")
    for tid in TIDS:
        for p in range(1, max_pages + 1):
            urls.append(LIST_URL.format(tid=tid, page=p))
    return urls


def parse_list(html: str, url: str) -> list[dict]:
    out: list[dict] = []
    for chunk in _CHUNK_RE.findall(html):
        bid = first_group(r'href="/Novel/(\d+)/"', chunk)
        if not bid:
            continue
        title = clean_text(first_group(r'style="font-size: 14px[^"]*"[^>]*>([^<]+)</a>', chunk, default=""))
        if not title:
            title = clean_text(first_group(r'<img[^>]+alt="([^"]+)"', chunk, default=""))
        if not title:
            continue
        info = first_group(r"综合信息：([\s\S]*?)<br", chunk, default="")
        score = parse_score(first_group(r'class="font_red">([\d.]+)分', info))
        cat = first_group(r'<a[^>]*href="/List/\?tid=\d+"[^>]*>([^<]+)</a>', info, default="")
        date = first_group(r"/\s*(\d{4}/\d{1,2}/\d{1,2})\s*/", info)
        words = parse_words(first_group(r"/\s*(\d+)字", info))
        desc = first_group(r"\d+字\s*<br\s*/?>([\s\S]*?)(?:</li>|$)", chunk, default="")
        out.append(
            {
                "bid": bid,
                "title": title,
                "author": clean_text(first_group(r"作\s*者：\s*<a[^>]*>([^<]+)</a>", chunk, default="")),
                "url": f"https://book.sfacg.com/Novel/{bid}/",
                "category_raw": cat,
                "subcategory": "",
                "status_raw": "",
                "word_count": words,
                "updated_at": parse_date(date),
                "synopsis": clean_text(desc),
                "tags": [],
                "score": score,
            }
        )
    return out


def detail_url(raw: dict) -> str | None:
    return f"{HOME}/Novel/{raw['bid']}/"


def parse_detail(html: str, raw: dict) -> dict:
    meta = og_meta(html)
    text = clean_text(html)
    out: dict = {"synopsis": og_description(html) or raw.get("synopsis", "")}
    m = re.search(r"字数：\s*(\d+)字\s*\[([^\]]+)\]", text)
    if m:
        out["word_count"] = parse_words(m.group(1))
        out["status_raw"] = m.group(2)
    m = re.search(r"类型：\s*([^\s]+)", text)
    if m and not raw.get("category_raw"):
        out["category_raw"] = m.group(1)
    return out
