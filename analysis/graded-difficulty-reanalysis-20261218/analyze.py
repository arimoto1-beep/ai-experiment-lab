"""難易度の研究 段階0：保存済みの実験データを難易度別に再集計する（モデル呼び出しなし）。

    python analysis/graded-difficulty-reanalysis-20261218/analyze.py

入力はリポジトリ内の保存データだけ。#2〜#4の第2セットの矛盾ごとの検出は、
Gitの対象外の集計スナップショット（spec_set2_json_normalization_with_haiku45_20261012/
analysis.json）から作り、公開用の派生CSV spec_set2_items.csv に保存する。スナップショットが
ない環境では、保存済みの派生CSVをそのまま使う。元の実験の採点・結論は変更しない。
"""

import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANALYSIS = HERE.parent
REPO = ANALYSIS.parent
SET2 = ANALYSIS / "spec_set2_json_normalization_with_haiku45_20261012"
KEYS = REPO / "benchmarks" / "spec_contradictions_set2" / "answer_keys"
SERIES = [("claude-haiku-5-5", "medium"), ("claude-haiku-5-5", "max"), ("claude-sonnet-4-6", "high"),
          ("claude-opus-4-8", "high"), ("claude-haiku-4-5", "default")]
LABEL = {("claude-haiku-5-5", "medium"): "Haiku 5.5 medium", ("claude-haiku-5-5", "max"): "Haiku 5.5 max",
         ("claude-sonnet-4-6", "high"): "Sonnet 4.6 high", ("claude-opus-4-8", "high"): "Opus 4.8 high",
         ("claude-haiku-4-5", "default"): "Haiku 4.5 default"}


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def wilson(k, n, z=1.959964):
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)


def rate_row(k, n):
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "wilson95_lo": lo, "wilson95_hi": hi}


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


# ---- #2〜#4 仕様矛盾 第2セット ----------------------------------------------------------

def answer_keys():
    keys = {}
    for p in sorted(KEYS.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        keys[d["spec"]] = [{"ids": tuple(sorted(c["requirement_ids"])), "size": len(c["requirement_ids"]),
                            "severity": c.get("severity")} for c in d["contradictions"]]
    return keys


def set2_items(keys):
    """矛盾ごと・試行ごとの検出（正規化後の採点）。"""
    out = HERE / "spec_set2_items.csv"
    snap = SET2 / "analysis.json"
    if not snap.is_file():
        return read_csv(out), None
    a = json.loads(snap.read_text(encoding="utf-8"))
    rows = []
    for t in a["trials"]:
        matched = {tuple(sorted(g)) for g in t["normalized"]["matched_groups"]}
        for i, c in enumerate(keys[t["spec"]], 1):
            rows.append({"model": t["model"], "effort": t["effort"], "spec": t["spec"], "trial": t["trial"],
                         "contradiction": f"{t['spec']}#{i}", "requirement_ids": "・".join(c["ids"]),
                         "size": c["size"], "severity": c["severity"], "detected": int(c["ids"] in matched)})
    write_csv(out, rows)
    return [{k: str(v) for k, v in r.items()} for r in rows], sha(snap)


def set2(keys):
    items, snap_sha = set2_items(keys)
    trials = read_csv(SET2 / "trials.csv")
    published = {(r["model"], r["effort"], r["requirement_count"]): int(r["normalized_tp"])
                 for r in read_csv(SET2 / "by_requirement_count.csv")}
    curves, models, item_table = [], [], []
    for m, e in SERIES:
        mine = [r for r in items if (r["model"], r["effort"]) == (m, e)]
        for size in (2, 3, 4):
            sub = [r for r in mine if int(r["size"]) == size]
            k = sum(int(r["detected"]) for r in sub)
            assert k == published[(m, e, str(size))], (m, e, size)  # 公開集計と一致することを確認
            curves.append({"study": "#2〜#4 仕様矛盾 第2セット", "series": LABEL[(m, e)], "model": m, "effort": e,
                           "level_factor": "最小要件集合の大きさ", "level": size,
                           "metric": "矛盾の検出（正規化後の要件ID集合の一致）", "distinct_items": len({r["contradiction"] for r in sub}),
                           **rate_row(k, len(sub))})
        for cid in sorted({r["contradiction"] for r in mine}, key=lambda x: (int(next(r["size"] for r in mine if r["contradiction"] == x)), x)):
            sub = [r for r in mine if r["contradiction"] == cid]
            item_table.append({"series": LABEL[(m, e)], "contradiction": cid, "size": int(sub[0]["size"]),
                               "requirement_ids": sub[0]["requirement_ids"], "detected": sum(int(r["detected"]) for r in sub),
                               "trials": len(sub)})
        tr = [r for r in trials if (r["model"], r["effort"]) == (m, e)]
        usd = [float(r["api_equivalent_usd"]) for r in tr]
        tp = sum(int(r["normalized_tp"]) for r in tr)
        fp = sum(int(r["normalized_fp"]) for r in tr)
        perfect = sum(r["normalized_perfect"] == "True" for r in tr)
        models.append({
            "series": LABEL[(m, e)], "model": m, "effort": e, "trials": len(tr),
            "strict_json_valid": sum(r["original_json_valid"] == "True" for r in tr),
            "fence_only_format_error": sum(r["fence_recovered"] == "True" for r in tr),
            "unparseable_after_normalization": sum(r["normalized_unparseable"] == "True" for r in tr),
            "detected": tp, "gold": tp + sum(int(r["normalized_fn"]) for r in tr), "false_positives": fp,
            "perfect_trials": perfect,
            "api_usd_total": round(sum(usd), 6), "api_usd_mean": round(statistics.mean(usd), 6),
            "api_usd_per_detected": round(sum(usd) / tp, 6) if tp else None,
            "api_usd_per_perfect_trial": round(sum(usd) / perfect, 6) if perfect else None,
            "wall_seconds_median": round(statistics.median(float(r["wall_seconds"]) for r in tr), 1),
        })
    return curves, models, item_table, snap_sha


# ---- #26 自己評価 -----------------------------------------------------------------------

def study26():
    d = ANALYSIS / "haiku-self-assessment-20261207"
    s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    runs = [r for r in json.loads((d / "public-runs.json").read_text(encoding="utf-8"))["attempted"]]
    size_of = {t["id"]: t["size"] for t in s["task_results"]}
    rows = []
    for size in (2, 3, 4):
        tasks = [t for t in s["task_results"] if t["size"] == size]
        k = sum(t["successes"] for t in tasks)
        n = sum(t["valid_s"] for t in tasks)
        usd = [float(r["api_equivalent_usd"]) for r in runs if r["phase"] == "S" and size_of.get(r["task"]) == size]
        rows.append({"study": "#26 自己評価（解答S）", "series": "Haiku 5.5 medium", "model": "claude-haiku-5-5",
                     "effort": "medium", "level_factor": "閉路を構成する要件数", "level": size,
                     "metric": "課題の成功（唯一の最小矛盾の完全一致）", "distinct_items": len(tasks), **rate_row(k, n),
                     "mean_prediction": round(statistics.mean(t["p"] for t in tasks), 4),
                     "api_usd_mean": round(statistics.mean(usd), 6) if usd else None})
    return rows, {"summary.json": sha(d / "summary.json"), "public-runs.json": sha(d / "public-runs.json")}


# ---- #35 経路選択：出力上限による中断と内容の誤り ------------------------------------------

ROUTE_STEPS = {"direct": ["direct"], "split": ["child1", "child2", "merge"]}


def study35():
    d = ANALYSIS / "route-selection-20261215"
    routes = [r for r in read_csv(d / "routes.csv") if r["phase"] == "main"]
    calls = [c for c in read_csv(d / "calls.csv") if c["phase"] == "main"]
    rows = []
    for diff in ("short", "dense"):
        for route in ("direct", "split"):
            cnt = {"合格": 0, "出力上限で中断": 0, "内容の誤り": 0, "形式の誤り（中断なし）": 0, "判定不能": 0}
            usd = []
            for r in [x for x in routes if x["difficulty"] == diff and x["route"] == route]:
                steps = [c for c in calls if c["case"] == r["case"] and c["repeat"] == r["repeat"]
                         and c["step"] in ROUTE_STEPS[route]]
                usd.append(float(r["usd"]))
                if r["formal"] == "True":
                    cnt["合格"] += 1
                elif any(c["stop_reason"] == "max_tokens" for c in steps):
                    cnt["出力上限で中断"] += 1
                elif r["format"] == "False":
                    cnt["形式の誤り（中断なし）"] += 1
                elif r["content"] == "FAIL":
                    cnt["内容の誤り"] += 1
                else:
                    cnt["判定不能"] += 1
            n = sum(cnt.values())
            rows.append({"study": "#35 経路選択（本番）", "series": {"direct": "直接実行", "split": "分解実行"}[route],
                         "level_factor": "課題の密度", "level": {"short": "短い題", "dense": "高密度の題"}[diff],
                         "n": n, **cnt, "api_usd_mean": round(statistics.mean(usd), 6),
                         "api_usd_per_pass": round(sum(usd) / cnt["合格"], 6) if cnt["合格"] else None})
    return rows, {"routes.csv": sha(d / "routes.csv"), "calls.csv": sha(d / "calls.csv")}


# ---- #32 Adaptive Thinking：易しい問題と難問 ---------------------------------------------

def study32():
    d = ANALYSIS / "adaptive-thinking-20261213"
    t = [r for r in read_csv(d / "trials.csv") if r["difficulty"] in ("easy", "hard")]
    rows = []
    for diff in ("easy", "hard"):
        for cond in ("A", "S", "H"):
            sub = [r for r in t if r["difficulty"] == diff and r["condition"] == cond]
            cnt = {"正答": sum(r["stop"] == "end_turn" and r["correct"] == "True" for r in sub),
                   "出力上限で中断": sum(r["stop"] == "max_tokens" for r in sub),
                   "内容の誤り": sum(r["stop"] == "end_turn" and r["correct"] != "True" for r in sub)}
            assert sum(cnt.values()) == len(sub)
            rows.append({"study": "#32 Adaptive Thinking（固定20問）", "model": "claude-haiku-5-5", "effort": "medium", "series": {"A": "基準", "S": "16Kシステム文", "H": "16K履歴"}[cond],
                         "level_factor": "問題の難しさ", "level": {"easy": "易しい四則演算", "hard": "難問"}[diff],
                         "n": len(sub), **cnt,
                         "thinking_median": statistics.median(int(r["thinking"] or 0) for r in sub),
                         "api_usd_mean": round(statistics.mean(float(r["api_equivalent_usd"]) for r in sub), 6)})
    return rows, {"trials.csv": sha(d / "trials.csv")}


# ---- #37 難易度の紹介：紹介なし条件の難易度別 ---------------------------------------------

def study37():
    d = ANALYSIS / "difficulty-framing-20261217"
    t = [r for r in read_csv(d / "trials.csv") if r["phase"] == "main"]
    rows = []
    for level in sorted({r["level"] for r in t}):
        sub = [r for r in t if r["level"] == level and r["condition"] == "A"]
        rows.append({"study": "#37 難易度の紹介（紹介なしA）", "series": "Haiku 5.5 high", "level_factor": "事前に見込んだ難しさ",
                     "level": level, **rate_row(sum(r["correct"] == "True" for r in sub), len(sub)),
                     "max_tokens_stops": sum(r["stop_reason"] == "max_tokens" for r in sub),
                     "thinking_median": statistics.median(int(r["thinking_tokens"] or 0) for r in sub),
                     "api_usd_mean": round(statistics.mean(float(r["usd"]) for r in sub), 6)})
    return rows, {"trials.csv": sha(d / "trials.csv")}


# 費用の算出条件。各実験が保存したAPI換算額をそのまま使い、この再分析では再計算しない。
COST_BASIS = [
    {"study": "#2〜#4 第2セット", "route": "Claude Code CLI・サブスクリプション認証（2026-10-12実行）",
     "unit_prices_usd_per_mtok": {"claude-haiku-5-5": "入力0.10・出力0.50・キャッシュ読み0.01・1時間書き込み0.20",
                                  "claude-haiku-4-5": "入力1・出力5・キャッシュ読み0.10・1時間書き込み2",
                                  "claude-sonnet-4-6": "入力3・出力15・キャッシュ読み0.30・1時間書き込み6",
                                  "claude-opus-4-8": "入力5・出力25・キャッシュ読み0.50・1時間書き込み10"},
     "pricing_checked_on": "Haiku 5.5・Opus 4.8は2026-10-11、Sonnet 4.6・Haiku 4.5は2026-10-12（Anthropic公式料金表）",
     "billing": "サブスクリプションの利用枠で実行。API換算額は実請求額ではない"},
    {"study": "#26", "route": "Claude Code CLI 2.1.302・サブスクリプション認証（2026-12-07実行）",
     "unit_prices_usd_per_mtok": {"claude-haiku-5-5": "入力0.10・出力0.50・キャッシュ読み0.01・1時間書き込み0.20"},
     "pricing_checked_on": "CLIの報告額。公式単価による計算と一致することを保存使用量で確認（例：T09-P1）",
     "billing": "サブスクリプションの利用枠で実行。API換算額は実請求額ではない"},
    {"study": "#32 固定20問", "route": "直接Messages API・APIキーの従量経路（2026-12-13実行）、キャッシュなし",
     "unit_prices_usd_per_mtok": {"claude-haiku-5-5": "入力0.10・出力0.50（Thinking込み）"},
     "pricing_checked_on": "元の実験の記録による", "billing": "従量経路。実請求額はこの再分析では照合していない"},
    {"study": "#35 本番", "route": "直接Messages API・既存の従量API経路（2026-12-15実行）、明示キャッシュなし",
     "unit_prices_usd_per_mtok": {"claude-haiku-5-5": "入力0.10・出力0.50（Thinking込み）"},
     "pricing_checked_on": "元の実験の監査（ai_lab/personal_api.py の単価表）による", "billing": "従量経路。実請求額はこの再分析では照合していない"},
    {"study": "#37 本番", "route": "直接Messages API・既存の従量API経路（2026-12-17実行）",
     "unit_prices_usd_per_mtok": {"claude-haiku-5-5": "入力0.10・出力0.50（Thinking込み）"},
     "pricing_checked_on": "元の実験の記録による", "billing": "従量経路。実請求額はこの再分析では照合していない"},
]
ACCOUNTING = ("この再分析のモデル呼び出しは0件、費用は0。表中の試行数・費用は元の実験（#2〜#4・#26・#32・#35・#37）で"
              "計上済みのもので、累計のモデル実行回数や費用に再度加えない。")

# 報告書から転記した、段階のある観測（再集計できる試行別データがないもの、または天井）
REPORTED = [
    {"study": "#15 B45 予備", "level_factor": "1行の語数", "levels": "8・11・14語", "observation": "3段階すべて21/21（天井）",
     "source": "instruction-constraints-20261126/report.md"},
    {"study": "#5 長文", "level_factor": "資料の長さ", "levels": "3段階", "observation": "1問で9/9正解（天井）",
     "source": "long_context_comparison_20261014/report.md"},
    {"study": "#31 分解の計画", "level_factor": "出力上限（難しさではない）", "levels": "4,096・8,192トークン",
     "observation": "計画の完結 2/4 と 4/4", "source": "task-decomposition-main-20261212/report.md"},
    {"study": "#32 入力長", "level_factor": "システム文の長さ（難しさではない）", "levels": "12K〜20K",
     "observation": "Thinkingの発生率が非単調（12K→14Kで20/20→7/20、16K→18K→20Kで3/20→19/20→6/20）",
     "source": "adaptive-thinking-20261213/report.md"},
]


def main():
    keys = answer_keys()
    curves, models, items, snap_sha = set2(keys)
    s26, h26 = study26()
    s35, h35 = study35()
    s32, h32 = study32()
    s37, h37 = study37()
    result = {
        "generated_by": "analyze.py", "model_calls": 0, "accounting": ACCOUNTING, "cost_basis": COST_BASIS,
        "inputs_sha256_lf": {
            "spec_set2/trials.csv": sha(SET2 / "trials.csv"),
            "spec_set2/by_requirement_count.csv": sha(SET2 / "by_requirement_count.csv"),
            "spec_set2/analysis.json（Git対象外のスナップショット）": snap_sha or "未使用（派生CSVを使用）",
            **{f"answer_keys/{p.name}": sha(p) for p in sorted(KEYS.glob('*.json'))},
            **{f"#26/{k}": v for k, v in h26.items()}, **{f"#35/{k}": v for k, v in h35.items()},
            **{f"#32/{k}": v for k, v in h32.items()}, **{f"#37/{k}": v for k, v in h37.items()},
        },
        "spec_set2_curves": curves, "spec_set2_models": models, "spec_set2_items": items,
        "study26_by_size": s26, "study35_outcomes": s35, "study32_outcomes": s32, "study37_by_level": s37,
        "reported_only": REPORTED,
    }
    (HERE / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(HERE / "levels.csv", [
        {k: r.get(k) for k in ("study", "series", "level_factor", "level", "metric", "distinct_items", "k", "n", "rate",
                               "wilson95_lo", "wilson95_hi")} for r in curves + s26 + s37])
    write_csv(HERE / "outcomes.csv", [
        {k: r.get(k) for k in ("study", "series", "level_factor", "level", "n", "合格", "正答", "出力上限で中断",
                               "内容の誤り", "形式の誤り（中断なし）", "判定不能", "api_usd_mean")} for r in s35 + s32])
    write_csv(HERE / "spec_set2_models.csv", models)
    for r in curves:
        print(f"{r['series']:18} {r['level']}要件 {r['k']:>2}/{r['n']:<2} {r['rate']:.0%}  [{r['wilson95_lo']:.2f}, {r['wilson95_hi']:.2f}]")


if __name__ == "__main__":
    main()
