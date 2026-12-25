"""七猫中文网（qimao.com）——书库列表页为服务端渲染，卡片内已含全部元数据。"""
from __future__ import annotations

import re

from ..taxonomy import parse_date, parse_words
from .common import clean_text, first_group

KEY = "qimao"
NAME = "七猫中文网"
HOME = "https://www.qimao.com"
ALL_URL = "https://www.qimao.com/shuku/a-a-a-a-a-a-a-click-{page}/"

_ITEM_RE = re.compile(r'<li[^>]*class="qm-cover-text-item[\s\S]*?</li>')
_CAT_LINK_RE = re.compile(r'href="(https://www\.qimao\.com/shuku/a-\d+-\d+-a-a-a-a-click)-1/"')


def targets(client, max_pages: int) -> list[str]:
    """全部书库 + 页面上发现的各分类链接。"""
    urls: list[str] = []
    page1 = client.get(ALL_URL.format(page=1))
    seen = set()
    if page1:
        for m in _CAT_LINK_RE.finditer(page1):
            base = m.group(1)
            if base in seen:
                continue
            seen.add(base)
            for p in range(1, max_pages + 1):
                urls.append(f"{base}-{p}/")
    for p in range(1, max_pages + 1):
        urls.append(ALL_URL.format(page=p))
    return urls


def parse_list(html: str, url: str) -> list[dict]:
    out: list[dict] = []
    for block in _ITEM_RE.findall(html):
        m = re.search(r'href="https://www\.qimao\.com/shuku/(\d+)/"', block)
        if not m:
            continue
        bid = m.group(1)
        title = first_group(r'class="s-tit"[^>]*>\s*<a[^>]*>([^<]+)</a>', block) or first_group(
            r'class="book-cover-src"[^>]*alt="([^"]+)"', block
        ) or first_group(r'<img[^>]+alt="([^"]+)"', block)
        if not title:
            continue
        desc = first_group(r'class="s-desc"[^>]*>([\s\S]*?)</span>', block, default="")
        out.append(
            {
                "bid": bid,
                "title": clean_text(title),
                "author": clean_text(first_group(r'class="s-author"[^>]*>([^<]+)</a>', block, default="")),
                "url": f"https://www.qimao.com/shuku/{bid}/",
                "category_raw": clean_text(first_group(r'class="s-category"[^>]*>([^<]+)</a>', block, default="")),
                "subcategory": clean_text(first_group(r'class="s-category"[^>]*>([^<]+)</a>', block, default="")),
                "status_raw": clean_text(first_group(r'class="s-status"[^>]*>([^<]+)</em>', block, default="")),
                "word_count": parse_words(first_group(r'class="s-words-num"[^>]*>([^<]+)</em>', block)),
                "updated_at": parse_date(first_group(r'class="s-update-time"[^>]*>([^<]+)</em>', block)),
                "synopsis": clean_text(desc),
                "tags": [],
                "score": None,
            }
        )
    return out


def detail_url(raw: dict) -> str | None:
    return None


def parse_detail(html: str, raw: dict) -> dict:
    return {}
