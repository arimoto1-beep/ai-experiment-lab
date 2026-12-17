"""Create shareable tables from the private B311 records (no full texts, summaries or message IDs).

Outputs: trials.csv, public-results.json, article-tables.md. Post-hoc text features are marked as such.
"""

from collections import Counter
import csv
from decimal import Decimal
import json
import re
from statistics import median

from . import grading, problems, run

LEVELS = {"easy": "簡単な問題", "hard": "比較的難しい問題"}
PAIRS = (("B", "A"), ("C", "A"), ("C", "B"))
VERIFY = re.compile(r"検算|確認")
TOP_ANSWER = re.compile(r"[#*\s]*答え[：:]")


def rows(phase):
    review = run.read(run.HERE / "summary-review.json")[phase]
    folder = run.PRIVATE / phase
    out = []
    for position, (problem, rep, condition) in enumerate(problems.schedule(phase)):
        name = problems.trial_id(problem, rep, condition)
        score = run.read(folder / f"{name}-score.json")
        response = run.read(folder / f"{name}-response.json")
        dispatch = run.read(folder / f"{name}-dispatch.json")
        obs = response["observation"]
        text = run.body(obs, "text")
        thinking = score["thinking_tokens"]
        lines = [line for line in text.splitlines() if line.strip()]
        out.append({
            "phase": phase, "trial": name, "position": position, "problem": problem.id, "level": problem.level,
            "repeat": rep, "condition": condition, "sent_jst": dispatch["sent_jst"],
            "request_max_tokens": dispatch["request_max_tokens"], "stop_reason": score["stop"],
            "correct": score["score"]["correct"], "format_strict": score["score"]["format_strict"],
            "value": score["score"]["value"], "input_tokens": score["input_tokens"],
            "output_tokens": score["output_tokens"], "thinking_tokens": thinking,
            "answer_tokens": score["output_tokens"] - thinking if thinking is not None else None,
            "thinking_positive": thinking is not None and thinking > 0,
            "api_seconds": obs["wall_seconds"], "request_seconds": round(response["request_seconds"], 3),
            "usd": score["usd"],
            **{f"auto_{k}": v for k, v in score["summary"].items()},
            "review_category": review[name]["category"],
            # Post-hoc features of the final answer text (not pre-registered).
            "posthoc_answer_chars": len(text),
            "posthoc_answer_first_line": len(lines) > 1 and bool(TOP_ANSWER.match(lines[0])),
            "posthoc_verification_words": bool(VERIFY.search(text)),
            "input_sha256": dispatch["messages_sha256"], "output_sha256": run.digest(text),
        })
    return out


def stats(values):
    values = [v for v in values if v is not None]
    return {"n": len(values), "median": median(values) if values else None,
            "min": min(values) if values else None, "max": max(values) if values else None}


def cell(group):
    return {
        "trials": len(group), "correct": sum(r["correct"] for r in group),
        "format_strict": sum(r["format_strict"] for r in group),
        "max_tokens": sum(r["stop_reason"] == "max_tokens" for r in group),
        "thinking_positive": sum(r["thinking_positive"] for r in group),
        "thinking_tokens": stats([r["thinking_tokens"] for r in group]),
        "thinking_values": [r["thinking_tokens"] for r in sorted(group, key=lambda r: r["repeat"])],
        "answer_tokens": stats([r["answer_tokens"] for r in group]),
        "answer_values": [r["answer_tokens"] for r in sorted(group, key=lambda r: r["repeat"])],
        "output_tokens": stats([r["output_tokens"] for r in group]),
        "input_tokens": stats([r["input_tokens"] for r in group]),
        "api_seconds": stats([r["api_seconds"] for r in group]),
        "usd": str(sum(Decimal(r["usd"]) for r in group)),
        "summary_text": sum(r["auto_summary_has_text"] for r in group),
        "auto_flags": {k: sum(r[f"auto_{k}"] for r in group)
                       for k in ("difficulty_words", "framing_phrase", "trick_words", "recheck_words")},
        "review": dict(Counter(r["review_category"] for r in group)),
        "posthoc_answer_first_line": sum(r["posthoc_answer_first_line"] for r in group),
        "posthoc_verification_words": sum(r["posthoc_verification_words"] for r in group),
    }


def paired(data, level, metric):
    """Same problem, same repeat: direction of the difference between two introductions."""
    index = {(r["problem"], r["repeat"], r["condition"]): r[metric] for r in data if r["level"] == level}
    keys = sorted({(p, rep) for p, rep, _ in index})
    result = {}
    for left, right in PAIRS:
        diffs = [index[(p, rep, left)] - index[(p, rep, right)] for p, rep in keys]
        result[f"{left}-{right}"] = {"pairs": len(diffs), "up": sum(d > 0 for d in diffs),
                                    "down": sum(d < 0 for d in diffs), "tie": sum(d == 0 for d in diffs),
                                    "median_diff": median(diffs), "diffs": diffs}
    return result


def summarize(data, phase_record):
    by = lambda **kw: [r for r in data if all(r[k] == v for k, v in kw.items())]  # noqa: E731
    phase_problems = sorted({r["problem"] for r in data})
    return {
        "phase_record": phase_record,
        "totals": {"trials": len(data), "correct": sum(r["correct"] for r in data),
                   "usd": str(sum(Decimal(r["usd"]) for r in data)),
                   "input_tokens": sum(r["input_tokens"] for r in data),
                   "output_tokens": sum(r["output_tokens"] for r in data),
                   "thinking_tokens": sum(r["thinking_tokens"] or 0 for r in data),
                   "max_output_tokens": max(r["output_tokens"] for r in data),
                   "max_tokens_stops": sum(r["stop_reason"] == "max_tokens" for r in data),
                   "request_cap_values": sorted({r["request_max_tokens"] for r in data}),
                   "summaries_with_text": sum(r["auto_summary_has_text"] for r in data),
                   "first_sent_jst": min(r["sent_jst"] for r in data),
                   "max_api_seconds": max(r["api_seconds"] for r in data)},
        "cells": {p: {c: cell(by(problem=p, condition=c)) for c in problems.CONDITIONS} for p in phase_problems},
        "levels": {lv: {c: cell(by(level=lv, condition=c)) for c in problems.CONDITIONS}
                   for lv in LEVELS if by(level=lv)},
        "conditions": {c: cell(by(condition=c)) for c in problems.CONDITIONS},
        "paired": {lv: {m: paired(data, lv, m) for m in ("thinking_tokens", "answer_tokens", "api_seconds")}
                   for lv in LEVELS if len({r["repeat"] for r in by(level=lv)}) > 0},
    }


def fmt(value, digits=0):
    if value is None:
        return "—"
    return f"{value:,.{digits}f}"


def tables(result):
    main = result["main"]
    lines = ["# AI実験室 #37 記事用集計表", "",
             "公開集計（`public-results.json`）から `analyze.py` が生成。本番48試行、Claude Haiku 5.5・effort high・出力上限16,384。"
             "条件Aは前置きなしではなく、難易度に触れない同じ長さの中立文「これから一つ問題を出します。」を置いた条件。"
             "全件正答のため、難易度の紹介が正答率に与える影響は評価できない。",
             "", "## 問題×条件（各4試行）", "",
             "| 問題 | 条件 | 正答 | Thinking発生 | Thinking 中央値（範囲） | 最終回答 中央値 | 回答時間 中央値 | 費用 USD |",
             "| --- | --- | ---: | ---: | --- | ---: | ---: | ---: |"]
    for pid, conds in main["cells"].items():
        for c, row in conds.items():
            t = row["thinking_tokens"]
            lines.append(f"| {pid} | {c} {problems.CONDITION_LABELS[c]} | {row['correct']}/{row['trials']} | "
                         f"{row['thinking_positive']}/{row['trials']} | {fmt(t['median'], 1)}（{t['min']}〜{t['max']}） | "
                         f"{fmt(row['answer_tokens']['median'], 1)} | {fmt(row['api_seconds']['median'], 2)}秒 | "
                         f"{row['usd']} |")
    lines += ["", "## 難易度区分×条件（各8試行）", "",
              "| 区分 | 条件 | 正答 | Thinking 中央値 | 最終回答 中央値 | 回答時間 中央値 | 費用 USD | 要約で紹介に言及 |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for lv, conds in main["levels"].items():
        for c, row in conds.items():
            lines.append(f"| {LEVELS[lv]} | {c} {problems.CONDITION_LABELS[c]} | {row['correct']}/{row['trials']} | "
                         f"{fmt(row['thinking_tokens']['median'], 1)} | {fmt(row['answer_tokens']['median'], 1)} | "
                         f"{fmt(row['api_seconds']['median'], 2)}秒 | {row['usd']} | "
                         f"{row['review'].get('framing_ref', 0)}/{row['trials']} |")
    lines += ["", "## 対応のある比較（同じ問題・同じ反復、各8組）", "",
              "| 区分 | 指標 | 比較 | 増加 | 減少 | 同値 | 差の中央値 |", "| --- | --- | --- | ---: | ---: | ---: | ---: |"]
    names = {"thinking_tokens": "Thinking", "answer_tokens": "最終回答トークン", "api_seconds": "回答時間（秒）"}
    for lv, metrics in main["paired"].items():
        for metric, comps in metrics.items():
            for comp, row in comps.items():
                lines.append(f"| {LEVELS[lv]} | {names[metric]} | {comp} | {row['up']} | {row['down']} | {row['tie']} | "
                             f"{fmt(row['median_diff'], 2 if metric == 'api_seconds' else 1)} |")
    lines += ["", "## 公式要約の言及（開発AIの分類、条件別）", "",
              "| 条件 | 紹介への明示的な言及 | 難易度への言及のみ | 言及なし | 要約なし | 機械: 難易度の語 | 機械: 紹介の言い回し | 機械: 罠の語 | 機械: 検算の語 |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for c, row in main["conditions"].items():
        rv, af = row["review"], row["auto_flags"]
        lines.append(f"| {c} {problems.CONDITION_LABELS[c]} | {rv.get('framing_ref', 0)} | {rv.get('difficulty_only', 0)} | "
                     f"{rv.get('none', 0)} | {rv.get('no_summary', 0)} | {af['difficulty_words']} | "
                     f"{af['framing_phrase']} | {af['trick_words']} | {af['recheck_words']} |")
    lines += ["", "機械判定は語句一致で、モデル自身の「simple sum」などにも反応する（A条件の2件）。分類は開発AIが全文を読んで付けた。", "",
              "## 事後分析: 最終回答の書き方（事前登録外）", "",
              "| 区分 | 条件 | 冒頭にも答えを置いた | 「検算」「確認」を含む |", "| --- | --- | ---: | ---: |"]
    for lv, conds in main["levels"].items():
        for c, row in conds.items():
            lines.append(f"| {LEVELS[lv]} | {c} {problems.CONDITION_LABELS[c]} | {row['posthoc_answer_first_line']}/{row['trials']} | "
                         f"{row['posthoc_verification_words']}/{row['trials']} |")
    return "\n".join(lines) + "\n"


def main():
    result, all_rows = {}, []
    for phase in ("pilot", "main"):
        data = rows(phase)
        all_rows += data
        result[phase] = summarize(data, run.read(run.PRIVATE / phase / "phase.json"))
    with (run.HERE / "trials.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(all_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(all_rows)
    (run.HERE / "public-results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8", newline="\n")
    (run.HERE / "article-tables.md").write_text(tables(result), encoding="utf-8", newline="\n")
    print(json.dumps(result["main"]["totals"], ensure_ascii=False))


if __name__ == "__main__":
    main()
