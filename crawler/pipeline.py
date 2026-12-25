"""采集编排：列表页 → 解析 → 可选详情页补全 → data/raw/<site>.jsonl"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone

from .http_client import HttpClient
from .sites import PENDING, REGISTRY


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def crawl_site(key: str, client: HttpClient, max_pages: int, detail_limit: int) -> list[dict]:
    mod = REGISTRY[key]
    urls = mod.targets(client, max_pages)
    print(f"[{key}] 列表页 {len(urls)} 个")
    books: dict[str, dict] = {}
    for idx, url in enumerate(urls, 1):
        html = client.get(url)
        if not html:
            continue
        try:
            items = mod.parse_list(html, url)
        except Exception as e:
            print(f"  [parse_list error] {url}: {e}")
            continue
        for it in items:
            bid = str(it.get("bid") or "").strip()
            if not bid or not it.get("title"):
                continue
            it["bid"] = bid
            if bid in books:
                for k, v in it.items():
                    if v and not books[bid].get(k):
                        books[bid][k] = v
            else:
                it["site"] = key
                it["crawled_at"] = now_iso()
                it["list_url"] = url
                books[bid] = it
        if idx % 10 == 0 or idx == len(urls):
            print(f"  [{key}] {idx}/{len(urls)} 页，累计 {len(books)} 本 (ok={client.stats['ok']} fail={client.stats['fail']})")

    if detail_limit > 0:
        cands = [b for b in books.values() if mod.detail_url(b)]
        # 缺简介/状态/更新时间的优先补全
        cands.sort(key=lambda b: (bool(b.get("synopsis")), bool(b.get("status_raw")), bool(b.get("updated_at")), b["bid"]))
        todo = cands[:detail_limit]
        print(f"[{key}] 详情页补全 {len(todo)}/{len(cands)}")
        for i, b in enumerate(todo, 1):
            du = mod.detail_url(b)
            html = client.get(du)
            if not html:
                continue
            try:
                extra = mod.parse_detail(html, b)
            except Exception as e:
                print(f"  [parse_detail error] {du}: {e}")
                continue
            for k, v in (extra or {}).items():
                if v not in (None, "", []):
                    b[k] = v
            if i % 20 == 0 or i == len(todo):
                print(f"  [{key}] 详情 {i}/{len(todo)}")
    return sorted(books.values(), key=lambda b: (len(b["bid"]), b["bid"]))


def main() -> None:
    ap = argparse.ArgumentParser(description="抓取小说站点的书目元数据（不含正文）")
    ap.add_argument("--sites", default="qimao,qidian,ciweimao,sfacg", help="逗号分隔的站点 key，或 all")
    ap.add_argument("--pages", type=int, default=2, help="每个列表入口最多翻多少页")
    ap.add_argument("--detail-limit", type=int, default=60, help="每站最多补全多少本详情，0 表示跳过")
    ap.add_argument("--delay", type=float, default=1.0, help="同域名请求最小间隔秒数")
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--no-robots", action="store_true", help="忽略 robots.txt（不建议）")
    ap.add_argument("--timeout", type=float, default=15.0)
    args = ap.parse_args()

    keys = list(REGISTRY) if args.sites == "all" else [s.strip() for s in args.sites.split(",") if s.strip()]
    unknown = [k for k in keys if k not in REGISTRY]
    if unknown:
        print(f"未适配的站点: {unknown}")
        for k in unknown:
            if k in PENDING:
                print(f"  - {k}: {PENDING[k]}")
        keys = [k for k in keys if k in REGISTRY]

    os.makedirs(args.out, exist_ok=True)
    client = HttpClient(delay=args.delay, timeout=args.timeout, respect_robots=not args.no_robots)
    for key in keys:
        t0 = time.time()
        before = dict(client.stats)
        recs = crawl_site(key, client, args.pages, args.detail_limit)
        path = os.path.join(args.out, f"{key}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        ok = client.stats["ok"] - before["ok"]
        fail = client.stats["fail"] - before["fail"]
        print(f"[{key}] 写出 {len(recs)} 本 -> {path}（请求 ok={ok} fail={fail}，耗时 {time.time() - t0:.0f}s）")
    print("采集完成。", client.stats)


if __name__ == "__main__":
    main()
