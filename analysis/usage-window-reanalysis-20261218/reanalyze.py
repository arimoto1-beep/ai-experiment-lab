"""B338 段階0：保存済みの CLI 実行記録（stream-json）から、5時間枠・週間枠の利用率と消費量の関係を再分析する。

新しいモデル呼び出しはしない。入力は results/（Git 管理外）の *stream.jsonl。
公開用の出力には、セッションID・作業パス・応答本文を含めない。

使い方: python -I reanalyze.py REPO_ROOT OUT_DIR
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

JST = timezone(timedelta(hours=9))


def load_prices(repo: Path) -> dict[str, dict[str, float]]:
    sys.path.insert(0, str(repo))
    from ai_lab.pricing import PRICES_PER_MTOK  # noqa: PLC0415

    return PRICES_PER_MTOK


def price_key(name: str, prices: dict[str, Any]) -> str | None:
    for key in prices:
        if name == key or re.fullmatch(re.escape(key) + r"-\d{8}", name):
            return key
    return None


EFFORT_IN_PATH = re.compile(r"(?:^|[-_/])(low|medium|high|xhigh|max|default)(?:[-_/]|$)")


# 結果ファイルに effort が無く、報告書・事前登録に記載がある実験（出典は各 analysis/ の文書）。
DOCUMENTED_EFFORT = {
    "review_perspectives_20261109": "medium",  # analysis/review-perspectives-20261109/preregistration.md
    "system_prompt_20261204_pilot": "medium",  # analysis/system-prompt-20261204/report.md
}

META_NAMES = ("run.json", "invocation.json", "request.json", "observation.json", "plan.json", "conditions.json",
              "progress.json", "frozen.json", "preflight.json")
EFFORT_JSON = re.compile(r'"effort(?:_requested|_flag)?"\s*:\s*"([a-z]+)"|--effort"?,?\s*"?([a-z]+)')


def effort_of(repo: Path, path: str, experiment: str, exp_effort: dict[str, str]) -> str:
    """実行ごとの effort。①パスの条件名、②実行ファイルに近いディレクトリの記録（値が1種類のとき）、③実験の既定値の順。"""
    sub = path.split("/", 2)[2] if path.count("/") >= 2 else ""
    m = EFFORT_IN_PATH.search(sub) or EFFORT_IN_PATH.search(experiment)
    if m:
        return m.group(1)
    d = (repo / path).parent
    root = repo / "results" / experiment
    while True:
        found: set[str] = set()
        for name in META_NAMES:
            f = d / name
            if f.is_file() and f.stat().st_size < 3_000_000:
                found.update(x for mm in EFFORT_JSON.finditer(f.read_text(encoding="utf-8", errors="replace"))
                             for x in mm.groups() if x)
        if len(found) == 1:
            return found.pop()
        if found:
            return "混在"
        if d == root or root not in d.parents:
            break
        d = d.parent
    return DOCUMENTED_EFFORT.get(experiment, exp_effort.get(experiment, "記録なし"))


def experiment_effort(repo: Path, experiment: str) -> str:
    """progress.json などに記録された effort が1種類だけなら、それを実験の既定値とする。"""
    found: set[str] = set()
    for p in (repo / "results" / experiment).glob("*.json"):
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        found.update(m.group(1) for m in re.finditer(r'"effort"\s*:\s*"([a-z]+)"', text))
    return found.pop() if len(found) == 1 else ("混在" if found else "記録なし")


def parse_stream(path: Path) -> dict[str, Any]:
    rles, init, result = [], {}, {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = d.get("type")
        if t == "rate_limit_event":
            rles.append(d.get("rate_limit_info") or {})
        elif t == "system" and d.get("subtype") == "init" and not init:
            init = d
        elif t == "result":
            result = d
    return {"rles": rles, "init": init, "result": result}


def window(ri: dict[str, Any], name: str) -> tuple[float | None, int | None]:
    w = (ri.get("unifiedWindows") or {}).get(name) or {}
    return w.get("utilization"), w.get("resetsAt")


def run_rows(repo: Path) -> list[dict[str, Any]]:
    prices = load_prices(repo)
    files = sorted(p for p in (repo / "results").rglob("*")
                   if p.is_file() and (p.name.endswith("stream.jsonl") or p.name in ("claude_stdout.txt", "cli-stdout.jsonl"))
                   and "req006" not in p.as_posix())
    exp_effort: dict[str, str] = {}
    rows = []
    for p in files:
        rel = p.relative_to(repo).as_posix()
        parsed = parse_stream(p)
        if not parsed["rles"]:
            continue
        experiment = rel.split("/")[1]
        if experiment not in exp_effort:
            exp_effort[experiment] = experiment_effort(repo, experiment)
        init, result = parsed["init"], parsed["result"]
        mu = result.get("modelUsage") or {}
        tok = defaultdict(int)
        api_usd, models = 0.0, []
        cw_1h = ((result.get("usage") or {}).get("cache_creation") or {}).get("ephemeral_1h_input_tokens", 0)
        cw_5m = ((result.get("usage") or {}).get("cache_creation") or {}).get("ephemeral_5m_input_tokens", 0)
        for name, u in mu.items():
            models.append(name)
            for k_src, k_dst in (("inputTokens", "input"), ("outputTokens", "output"), ("thinkingTokens", "thinking"),
                                 ("cacheReadInputTokens", "cache_read"), ("cacheCreationInputTokens", "cache_write")):
                tok[k_dst] += int(u.get(k_src) or 0)
            key = price_key(name, prices)
            if key:
                r = prices[key]
                # 書き込みTTLの内訳は最終応答の usage にしかないため、セッション全体は1時間TTLとみなす（取得コードと同じ前提）。
                api_usd += (int(u.get("inputTokens") or 0) * r["input"] + int(u.get("outputTokens") or 0) * r["output"]
                            + int(u.get("cacheReadInputTokens") or 0) * r["cache_read"]
                            + int(u.get("cacheCreationInputTokens") or 0) * r["cache_write_1h"]) / 1e6
            else:
                api_usd = math.nan
        first, last = parsed["rles"][0], parsed["rles"][-1]
        f5, r5 = window(first, "five_hour")
        f7, r7 = window(first, "seven_day")
        l5, _ = window(last, "five_hour")
        l7, _ = window(last, "seven_day")
        mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)
        rows.append({
            "experiment": experiment, "file": "/".join(rel.split("/")[2:]),
            "mtime_jst": mtime.astimezone(JST).strftime("%Y-%m-%d %H:%M:%S"), "mtime_epoch": round(mtime.timestamp(), 1),
            "cli_version": init.get("claude_code_version"), "auth": init.get("apiKeySource"),
            "init_model": init.get("model"), "models_used": "+".join(sorted(models)),
            "effort": effort_of(repo, rel, experiment, exp_effort),
            "num_turns": result.get("num_turns"), "duration_ms": result.get("duration_ms"),
            "input": tok["input"], "output": tok["output"], "thinking": tok["thinking"],
            "cache_read": tok["cache_read"], "cache_write": tok["cache_write"],
            "last_cache_write_1h": cw_1h, "last_cache_write_5m": cw_5m,
            "api_usd": round(api_usd, 6) if not math.isnan(api_usd) else "",
            "cli_cost_usd": result.get("total_cost_usd"),
            "n_rate_limit_events": len(parsed["rles"]),
            "status": first.get("status"), "rateLimitType": first.get("rateLimitType"),
            "isUsingOverage": any(x.get("isUsingOverage") for x in parsed["rles"]),
            "util_5h_first": f5, "util_5h_last": l5, "reset_5h": r5,
            "util_7d_first": f7, "util_7d_last": l7, "reset_7d": r7,
        })
    rows.sort(key=lambda r: r["mtime_epoch"])
    return rows


def windows(rows: list[dict[str, Any]], key_reset: str, key_util: str) -> list[dict[str, Any]]:
    """同じ resetsAt をもつ実行を一つの枠として、観測した利用率の増分と、その間の実行の消費量を比べる。

    利用率は各実行の途中（最初の応答の直後）の値。i 番目と j 番目の観測の差は、主に i〜j-1 番目の
    実行による消費と、同じアカウントの他の利用を含む。
    """
    groups: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r[key_reset] is not None and r[key_util] is not None:
            groups[r[key_reset]].append(r)
    out = []
    for reset, rs in sorted(groups.items()):
        rs.sort(key=lambda r: r["mtime_epoch"])
        between = rs[:-1]  # 最初の観測から最後の観測の直前の実行まで
        usd = sum(float(r["api_usd"] or 0) for r in between)
        out.append({
            "resetsAt_jst": datetime.fromtimestamp(reset, tz=JST).strftime("%Y-%m-%d %H:%M"),
            "n_runs": len(rs), "experiments": "+".join(sorted({r["experiment"] for r in rs})),
            "models": "+".join(sorted({r["models_used"] for r in rs})),
            "efforts": "+".join(sorted({r["effort"] for r in rs})),
            "first_jst": rs[0]["mtime_jst"], "last_jst": rs[-1]["mtime_jst"],
            "hours_before_reset_first": round((reset - rs[0]["mtime_epoch"]) / 3600, 2),
            "util_first": rs[0][key_util], "util_last": rs[-1][key_util],
            "util_min": min(r[key_util] for r in rs), "util_max": max(r[key_util] for r in rs),
            "delta_util": round(rs[-1][key_util] - rs[0][key_util], 4),
            "n_decreases": sum(1 for a, b in zip(rs, rs[1:]) if b[key_util] < a[key_util]),
            "between_api_usd": round(usd, 4),
            "between_output": sum(r["output"] for r in between),
            "between_thinking": sum(r["thinking"] for r in between),
            "between_input": sum(r["input"] for r in between),
            "between_cache_read": sum(r["cache_read"] for r in between),
            "between_cache_write": sum(r["cache_write"] for r in between),
            "usd_per_1pct": round(usd / (100 * (rs[-1][key_util] - rs[0][key_util])), 4)
            if rs[-1][key_util] > rs[0][key_util] else "",
        })
    return out


def gaps_and_resets(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """隣り合う実行の間で resetsAt が変わった箇所（リセット前後）を拾う。"""
    out = []
    for a, b in zip(rows, rows[1:]):
        for name, rk, uk in (("five_hour", "reset_5h", "util_5h_first"), ("seven_day", "reset_7d", "util_7d_first")):
            if a[rk] != b[rk]:
                out.append({"window": name, "before_jst": a["mtime_jst"], "after_jst": b["mtime_jst"],
                            "reset_before_jst": datetime.fromtimestamp(a[rk], tz=JST).strftime("%Y-%m-%d %H:%M") if a[rk] else "",
                            "reset_after_jst": datetime.fromtimestamp(b[rk], tz=JST).strftime("%Y-%m-%d %H:%M") if b[rk] else "",
                            "util_before": a[uk], "util_after": b[uk],
                            "after_minus_old_reset_h": round((b["mtime_epoch"] - a[rk]) / 3600, 2) if a[rk] else "",
                            "new_reset_minus_after_h": round((b[rk] - b["mtime_epoch"]) / 3600, 2) if b[rk] else ""})
    return out


def pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3 or statistics.pstdev(xs) == 0 or statistics.pstdev(ys) == 0:
        return None
    return round(statistics.correlation(xs, ys), 3)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rows = run_rows(repo)
    w5 = windows(rows, "reset_5h", "util_5h_first")
    w7 = windows(rows, "reset_7d", "util_7d_first")
    resets = gaps_and_resets(rows)
    write_csv(out / "runs.csv", rows)
    write_csv(out / "windows_5h.csv", w5)
    write_csv(out / "windows_7d.csv", w7)
    write_csv(out / "resets.csv", resets)

    # 相関（参考値）：増分が2%以上の5時間枠だけ。量子化（1%単位）の影響を減らすため。
    usable = [w for w in w5 if w["delta_util"] >= 0.02 and w["n_decreases"] == 0]
    corr = {}
    for k in ("between_api_usd", "between_output", "between_thinking", "between_input", "between_cache_read",
              "between_cache_write"):
        corr[k] = pearson([w[k] for w in usable], [w["delta_util"] for w in usable])
    # 同じ期間の 5時間枠と週間枠の増分の比
    pair = []
    for a, b in zip(rows, rows[1:]):
        if a["reset_5h"] == b["reset_5h"] and a["reset_7d"] == b["reset_7d"]:
            pair.append((b["util_5h_first"] - a["util_5h_first"], b["util_7d_first"] - a["util_7d_first"]))
    d5 = sum(x for x, _ in pair)
    d7 = sum(y for _, y in pair)
    summary = {
        "n_runs": len(rows),
        "n_runs_by_version": {v: sum(1 for r in rows if r["cli_version"] == v) for v in sorted({r["cli_version"] for r in rows})},
        "auth": sorted({str(r["auth"]) for r in rows}),
        "period_jst": [rows[0]["mtime_jst"], rows[-1]["mtime_jst"]],
        "models": {m: sum(1 for r in rows if r["models_used"] == m) for m in sorted({r["models_used"] for r in rows})},
        "efforts": {e: sum(1 for r in rows if r["effort"] == e) for e in sorted({r["effort"] for r in rows})},
        "status": sorted({str(r["status"]) for r in rows}), "any_overage": any(r["isUsingOverage"] for r in rows),
        "util_5h_values": sorted({r["util_5h_first"] for r in rows if r["util_5h_first"] is not None}),
        "util_7d_values": sorted({r["util_7d_first"] for r in rows if r["util_7d_first"] is not None}),
        "n_windows_5h": len(w5), "n_windows_7d": len(w7),
        "n_5h_windows_usable_for_corr": len(usable), "pearson_delta5h_vs": corr,
        "sum_delta_5h_over_same_window_pairs": round(d5, 4), "sum_delta_7d_over_same_window_pairs": round(d7, 4),
        "total_api_usd": round(sum(float(r["api_usd"] or 0) for r in rows), 4),
        "runs_with_multiple_rate_limit_events": sum(1 for r in rows if r["n_rate_limit_events"] > 1),
        "within_run_5h_increase": sum(1 for r in rows if (r["util_5h_last"] or 0) > (r["util_5h_first"] or 0)),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
