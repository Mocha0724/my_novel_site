"""AI 生成可能性打分（模型抽样）。

说明：这里打分看的是「书名 + 简介」文本，属于间接证据，不能当作全书由 AI 写作的定论。
它只是把结果标成「疑似」，置信度原样落盘，前端会写明判定依据。

环境变量（OpenAI 兼容接口）：
  AI_SCORING_API_BASE  默认 https://api.openai.com/v1
  AI_SCORING_API_KEY   必填才会真正调用
  AI_SCORING_MODEL     默认 gpt-4o-mini
没有 key 时跳过打分，所有条目保持 unknown。
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request
from datetime import datetime, timezone

SYSTEM_PROMPT = (
    "你是文本鉴伪助手。根据下面提供的网络小说书名、作者名和简介，判断这段文字由大语言模型批量生成的可能性。"
    '只输出一个 JSON：{"p": 0到1之间的小数, "reason": "不超过30字的中文理由"}。'
    "不要输出其它内容。注意：简介是营销文案，风格夸张不代表是 AI，要关注句式机械、空泛堆砌、模板化桥段等特征。"
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_cache(path: str) -> dict:
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_cache(path: str, cache: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=0)


def llm_prob(title: str, author: str, synopsis: str, timeout: float = 40.0) -> tuple[float | None, str, str]:
    """返回 (概率, 理由, 模型名)。失败返回 (None, 错误信息, "")。"""
    base = os.environ.get("AI_SCORING_API_BASE", "https://api.openai.com/v1").rstrip("/")
    key = os.environ.get("AI_SCORING_API_KEY", "")
    model = os.environ.get("AI_SCORING_MODEL", "gpt-4o-mini")
    if not key:
        return None, "未配置 AI_SCORING_API_KEY", ""
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"书名：{title}\n作者：{author}\n简介：{synopsis[:400] or '（无简介）'}"},
        ],
    }
    req = urllib.request.Request(
        base + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        content = content.strip().strip("`").replace("json", "", 1).strip() if content.startswith("```") else content
        parsed = json.loads(content[content.find("{"): content.rfind("}") + 1])
        p = float(parsed.get("p"))
        p = max(0.0, min(1.0, p))
        return p, str(parsed.get("reason", ""))[:60], model
    except Exception as e:
        return None, f"调用失败: {type(e).__name__}: {e}", ""


def apply_prob(ai: dict, p: float, reason: str, model: str) -> dict:
    """把概率落成 ai 字段（不覆盖来源方明确标注）。"""
    if ai.get("source") == "platform_label":
        return ai
    if p >= 0.75:
        return {"flag": "suspected", "source": "model_sample", "confidence": round(p, 2),
                "evidence": f"模型对简介抽样打分 {p:.2f}（{model}）：{reason}"}
    if p <= 0.25:
        return {"flag": "no", "source": "model_sample", "confidence": round(1 - p, 2),
                "evidence": f"模型对简介抽样打分 {p:.2f}（{model}）：{reason}"}
    return {"flag": "unknown", "source": "model_sample", "confidence": round(p, 2),
            "evidence": f"模型打分 {p:.2f} 处于灰区（{model}）：{reason}"}


def main() -> None:
    ap = argparse.ArgumentParser(description="对书目简介做 AI 生成可能性抽样打分（结果缓存到 JSON）")
    ap.add_argument("--books", default="data/books.jsonl")
    ap.add_argument("--cache", default="data/ai_scores.json")
    ap.add_argument("--limit", type=int, default=200, help="本次最多新打多少条")
    args = ap.parse_args()

    if not os.environ.get("AI_SCORING_API_KEY"):
        print("未设置 AI_SCORING_API_KEY，跳过模型打分（ai.flag 保持 来源标注/unknown）。")
        return
    cache = load_cache(args.cache)
    recs = [json.loads(line) for line in open(args.books, encoding="utf-8") if line.strip()]
    todo = [r for r in recs if r["id"] not in cache][: args.limit]
    print(f"待打分 {len(todo)} 条（已有缓存 {len(cache)} 条）")
    ok = 0
    for i, r in enumerate(todo, 1):
        p, reason, model = llm_prob(r["title"], r["author"], r.get("synopsis", ""))
        if p is None:
            print(f"  [{i}] {r['title']}: {reason}")
            if "未配置" in reason:
                break
            continue
        cache[r["id"]] = {"p": round(p, 3), "reason": reason, "model": model, "scored_at": _now()}
        ok += 1
        if i % 20 == 0 or i == len(todo):
            print(f"  {i}/{len(todo)} 已打分（成功 {ok}）")
            save_cache(args.cache, cache)
    save_cache(args.cache, cache)
    print(f"完成，共缓存 {len(cache)} 条 -> {args.cache}。重新运行 build_data 即可生效。")


if __name__ == "__main__":
    main()
