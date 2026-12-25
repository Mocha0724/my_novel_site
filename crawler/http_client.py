"""零依赖 HTTP 客户端：限速、重试、gzip、编码探测、robots.txt 检查。

只抓取列表页与详情页(元数据)，不抓章节正文。
"""
from __future__ import annotations

import gzip
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from urllib.parse import urlparse

# 部分站点(刺猬猫/起点)会对带爬虫标识的 UA 直接返回精简页或 404，默认用桌面浏览器 UA；
# 如需声明身份可设环境变量 NOVELINDEX_UA="... NovelIndexBot/0.1"
DEFAULT_UA = (os.environ.get("NOVELINDEX_UA") or "").strip() or (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_META_CHARSET = re.compile(rb'charset=["\']?\s*([a-zA-Z0-9_\-]+)', re.I)


def _decode(body: bytes, header_charset: str | None) -> str:
    candidates: list[str] = []
    if header_charset:
        candidates.append(header_charset)
    m = _META_CHARSET.search(body[:4096])
    if m:
        candidates.append(m.group(1).decode("ascii", "ignore"))
    candidates += ["utf-8", "gb18030"]
    for enc in candidates:
        try:
            return body.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return body.decode("utf-8", "replace")


class HttpClient:
    def __init__(
        self,
        delay: float = 1.0,
        timeout: float = 15.0,
        retries: int = 3,
        respect_robots: bool = True,
        ua: str = DEFAULT_UA,
        verbose: bool = True,
    ) -> None:
        self.delay = delay
        self.timeout = timeout
        self.retries = retries
        self.respect_robots = respect_robots
        self.ua = ua
        self.verbose = verbose
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self.stats = {"ok": 0, "fail": 0, "blocked": 0}

    # ---------- robots ----------
    def _robots_for(self, base: str) -> urllib.robotparser.RobotFileParser | None:
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": self.ua})
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    text = resp.read().decode("utf-8", "ignore")
                rp.parse(text.splitlines())
                self._robots[base] = rp
            except Exception:
                # 拿不到 robots 视为未声明限制
                self._robots[base] = None
        return self._robots[base]

    def _allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        rp = self._robots_for(base)
        if rp is None:
            return True
        try:
            return rp.can_fetch(self.ua, url)
        except Exception:
            return True

    # ---------- rate limit ----------
    def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc
        wait = self.delay * (0.85 + random.random() * 0.3)
        last = self._last_hit.get(host)
        if last is not None:
            gap = wait - (time.time() - last)
            if gap > 0:
                time.sleep(gap)
        self._last_hit[host] = time.time()

    # ---------- fetch ----------
    def get(self, url: str, referer: str | None = None) -> str | None:
        if not self._allowed(url):
            self.stats["blocked"] += 1
            if self.verbose:
                print(f"  [robots] blocked: {url}")
            return None
        headers = {
            "User-Agent": self.ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept-Encoding": "gzip",
        }
        if referer:
            headers["Referer"] = referer
        for attempt in range(1, self.retries + 1):
            self._throttle(url)
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    if resp.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                    text = _decode(raw, resp.headers.get_content_charset())
                    self.stats["ok"] += 1
                    return text
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    time.sleep(2.0 * attempt)
                    continue
                self.stats["fail"] += 1
                if self.verbose:
                    print(f"  [http {e.code}] {url}")
                return None
            except Exception as e:  # timeout / URLError / ssl
                if attempt < self.retries:
                    time.sleep(1.5 * attempt)
                    continue
                self.stats["fail"] += 1
                if self.verbose:
                    print(f"  [err {type(e).__name__}] {url}")
                return None
        return None


def strip_tags(html: str) -> str:
    t = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&#39;", "'")
    return re.sub(r"\s+", " ", t).strip()
