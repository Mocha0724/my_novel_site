"""站点适配器共用的小工具。"""
from __future__ import annotations

import html as _html
import re


def og_meta(html: str) -> dict[str, str]:
    """抽取 <meta property="og:..."> / <meta name="...">。"""
    out: dict[str, str] = {}
    for m in re.finditer(r'<meta\s+([^>]+)>', html):
        attrs = dict(re.findall(r'([\w:]+)\s*=\s*"([^"]*)"', m.group(1)))
        key = attrs.get("property") or attrs.get("name")
        content = attrs.get("content")
        if key and content and key not in out:
            out[key] = _html.unescape(content.strip())
    return out


def og_description(html: str) -> str:
    meta = og_meta(html)
    desc = meta.get("og:description") or meta.get("description") or ""
    return re.sub(r"\s+", " ", desc).strip()


def first_group(pattern: str, text: str, flags: int = 0, default=None):
    m = re.search(pattern, text, flags)
    return m.group(1).strip() if m else default


def clean_text(html: str) -> str:
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = _html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()
