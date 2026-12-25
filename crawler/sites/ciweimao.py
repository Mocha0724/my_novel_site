"""刺猬猫（ciweimao.com）——书库列表为表格行，详情页带 og:novel 元数据。"""
from __future__ import annotations

import re

from ..taxonomy import parse_date, parse_words
from .common import clean_text, first_group, og_description, og_meta

KEY = "ciweimao"
NAME = "刺猬猫"
HOME = "https://www.ciweimao.com"

SORTS = ["uptime", "total_click", "total_favor", "month_recommend"]
LIST_URL = "https://www.ciweimao.com/book_list/0-0-{sort}-0-0-0/quanbu/{page}"

_ROW_RE = re.compile(r"<tr[\s\S]*?</tr>")


def targets(client, max_pages: int) -> list[str]:
    urls = []
    for sort in SORTS:
        for p in range(1, max_pages + 1):
            urls.append(LIST_URL.format(sort=sort, page=p))
    return urls


def parse_list(html: str, url: str) -> list[dict]:
    out: list[dict] = []
    for row in _ROW_RE.findall(html):
        bid = first_group(r'href="https://www\.ciweimao\.com/book/(\d+)"', row)
        if not bid:
            continue
        title = first_group(r'<a href="https://www\.ciweimao\.com/book/\d+" title="([^"]+)"', row)
        if not title:
            continue
        cat = first_group(r'<p class="type">\[([^\]]+)\]</p>', row, default="")
        out.append(
            {
                "bid": bid,
                "title": clean_text(title),
                "author": clean_text(first_group(r'<p class="author">[\s\S]*?>([^<]+)</a>', row, default="")),
                "url": f"https://www.ciweimao.com/book/{bid}",
                "category_raw": cat,
                "subcategory": "",
                "status_raw": "",
                "word_count": parse_words(first_group(r'<p class="num">([^<]+)</p>', row)),
                "updated_at": parse_date(first_group(r'<p class="date">([^<]+)</p>', row)),
                "synopsis": "",
                "tags": [],
                "score": None,
            }
        )
    return out


def detail_url(raw: dict) -> str | None:
    return f"{HOME}/book/{raw['bid']}"


def parse_detail(html: str, raw: dict) -> dict:
    meta = og_meta(html)
    text = clean_text(html)
    out: dict = {
        "subcategory": meta.get("og:novel:category") or "",
        "synopsis": og_description(html),
    }
    m = re.search(r"总字数：\s*([\d,]+)", text)
    if m:
        out["word_count"] = parse_words(m.group(1))
    m = re.search(r"(连载中|已完结|完结|暂停更新)", text)
    if m:
        out["status_raw"] = m.group(1)
    m = re.search(r"最后更新：[\s\S]{0,120}?\[\s*([\d\-: ]+)\]", text)
    if m:
        out["updated_at"] = parse_date(m.group(1))
    return out
