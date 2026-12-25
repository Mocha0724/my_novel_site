"""归一化 + 合并 AI 打分缓存 → 输出前端所需静态数据分片。

用法：python3 -m crawler.build_data [--raw data/raw] [--out-site site/data] [--master data/books.jsonl]
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import shutil
import zlib
from collections import Counter
from datetime import datetime, timezone

from .ai_score import apply_prob, load_cache
from .normalize import normalize
from .taxonomy import CATEGORIES


SYN_MAX = 80  # 简介只保留极短节选，避免整段搬运受版权保护的文案


def excerpt(text: str | None, n: int = SYN_MAX) -> str:
    s = (text or "").strip()
    return s if len(s) <= n else s[:n].rstrip() + "…"


def compact(r: dict, with_syn: bool = True) -> dict:
    d = {
        "i": r["id"], "t": r["title"], "a": r["author"], "s": r["site"], "sn": r["site_name"],
        "u": r["url"], "c": r["category"], "k": r["category_key"], "ch": r["channel"],
        "sc": r["subcategory"], "st": r["status"], "w": r["word_count"], "r": r["score"],
        "d": r["updated_at"], "p": r["py"], "ai": r["ai"]["flag"],
    }
    if with_syn:
        d["x"] = excerpt(r["synopsis"])
    return d


def _sort_key_latest(r: dict):
    return (r["updated_at"] or "0000-00-00", r["word_count"] or 0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--site-data", default="site/data")
    ap.add_argument("--master", default="data/books.jsonl")
    ap.add_argument("--ai-cache", default="data/ai_scores.json")
    args = ap.parse_args()

    # 1) 读原始数据
    raws: list[dict] = []
    for path in sorted(glob.glob(os.path.join(args.raw, "*.jsonl"))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    raws.append(json.loads(line))

    # 2) 归一化 + 按 id 去重（保留信息更全的一条）
    merged: dict[str, dict] = {}
    for raw in raws:
        try:
            rec = normalize(raw)
        except Exception as e:
            print(f"  [skip bad record] {raw.get('site')}:{raw.get('bid')} {e}")
            continue
        old = merged.get(rec["id"])
        if old is None:
            merged[rec["id"]] = rec
        else:
            filled_old = sum(1 for v in old.values() if v)
            filled_new = sum(1 for v in rec.values() if v)
            if filled_new > filled_old:
                merged[rec["id"]] = rec

    # 3) 应用 AI 打分缓存
    cache = load_cache(args.ai_cache)
    applied = 0
    for rec in merged.values():
        c = cache.get(rec["id"])
        if c and isinstance(c.get("p"), (int, float)):
            rec["ai"] = apply_prob(rec["ai"], float(c["p"]), str(c.get("reason", "")), str(c.get("model", "")))
            applied += 1

    records = sorted(merged.values(), key=lambda r: (r["category_key"], _sort_key_latest(r)), reverse=False)

    # 4) 写主数据（本地工作数据，含简介节选；不入库）
    os.makedirs(os.path.dirname(args.master) or ".", exist_ok=True)
    with open(args.master, "w", encoding="utf-8") as f:
        for r in records:
            out = dict(r)
            out["synopsis"] = excerpt(out.get("synopsis"))
            f.write(json.dumps(out, ensure_ascii=False) + "\n")

    # 5) 输出前端分片
    out = args.site_data
    for sub in ("c", "s", "d", "r"):
        d = os.path.join(out, sub)
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d, exist_ok=True)

    # 5.1 分类分片
    by_cat: dict[str, list[dict]] = {}
    for r in records:
        by_cat.setdefault(r["category_key"], []).append(r)
    cats_meta = []
    for key, name, channel in CATEGORIES:
        items = by_cat.get(key, [])
        if not items:
            continue
        items.sort(key=_sort_key_latest, reverse=True)
        with open(os.path.join(out, "c", f"{key}.json"), "w", encoding="utf-8") as f:
            json.dump([compact(r) for r in items], f, ensure_ascii=False, separators=(",", ":"))
        cats_meta.append({"key": key, "name": name, "channel": channel, "count": len(items)})

    # 5.2 搜索分片
    n = len(records)
    n_search = max(1, min(16, math.ceil(n / 3000)))
    n_detail = max(1, min(64, math.ceil(n / 500)))
    s_buckets: list[list[list]] = [[] for _ in range(n_search)]
    d_buckets: dict[int, dict] = {i: {} for i in range(n_detail)}
    for r in records:
        h = zlib.crc32(r["id"].encode("utf-8"))
        s_buckets[h % n_search].append(
            [r["id"], r["title"], r["author"], r["py"], r["site_name"], r["category"], r["url"], r["ai"]["flag"]]
        )
        full = dict(r)
        full["synopsis"] = excerpt(full.get("synopsis"))
        full["ai_evidence"] = full["ai"].get("evidence", "")
        d_buckets[h % n_detail][r["id"]] = full
    for i, bucket in enumerate(s_buckets):
        with open(os.path.join(out, "s", f"{i}.json"), "w", encoding="utf-8") as f:
            json.dump(bucket, f, ensure_ascii=False, separators=(",", ":"))
    for i, bucket in d_buckets.items():
        with open(os.path.join(out, "d", f"{i}.json"), "w", encoding="utf-8") as f:
            json.dump(bucket, f, ensure_ascii=False, separators=(",", ":"))

    # 5.3 榜单
    TOP = 60
    by_latest = sorted(records, key=_sort_key_latest, reverse=True)[:TOP]
    by_words = sorted([r for r in records if r["word_count"]], key=lambda r: r["word_count"], reverse=True)[:TOP]
    by_score = sorted([r for r in records if isinstance(r["score"], (int, float))], key=lambda r: r["score"], reverse=True)[:TOP]
    by_new = sorted(records, key=lambda r: (r["crawled_at"], r["id"]), reverse=True)[:TOP]
    rank = {
        "latest": [compact(r, False) for r in by_latest],
        "words": [compact(r, False) for r in by_words],
        "score": [compact(r, False) for r in by_score],
        "new": [compact(r, False) for r in by_new],
    }
    with open(os.path.join(out, "r", "rank.json"), "w", encoding="utf-8") as f:
        json.dump(rank, f, ensure_ascii=False, separators=(",", ":"))

    # 5.4 meta
    site_names = {r["site"]: r["site_name"] for r in records}
    site_counts = Counter(r["site"] for r in records)
    ai_counts = Counter(r["ai"]["flag"] for r in records)
    status_counts = Counter(r["status"] for r in records)
    dates = sorted(d for d in (r["updated_at"] for r in records) if d)
    meta = {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total": n,
        "categories": cats_meta,
        "sites": [{"key": k, "name": site_names[k], "count": site_counts[k]} for k in sorted(site_counts)],
        "ai_counts": {k: ai_counts.get(k, 0) for k in ("yes", "suspected", "no", "unknown")},
        "status_counts": {k: status_counts.get(k, 0) for k in ("完结", "连载", "未知")},
        "updated_range": [dates[0], dates[-1]] if dates else None,
        "shards": {"search": n_search, "detail": n_detail},
        "ai_applied": applied,
    }
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    print(f"总书目 {n} 本 | 分类 {len(cats_meta)} 个 | 站点 {len(site_counts)} 个 | 搜索分片 {n_search} | 详情分片 {n_detail}")
    print("站点分布:", dict(site_counts))
    print("AI 分布:", dict(ai_counts), "| 状态:", dict(status_counts))
    if dates:
        print("更新日期范围:", dates[0], "~", dates[-1])


if __name__ == "__main__":
    main()
