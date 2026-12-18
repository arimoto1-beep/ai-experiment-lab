"""Create shareable tables from the private B318 records (no full texts, summaries or message IDs).

Outputs: trials.csv, public-results.json, article-tables.md. Developer-review fields are marked review_*.
"""

from collections import Counter
import csv
from decimal import Decimal
import json
from statistics import median

from . import problems, run

PAIR_LABELS = {"Q1": "9.11 と 9.9", "Q2": "3.12 と 3.2", "Q3": "9.10 と 9.1", "Q4": "10.2 と 9.11",
               "P1": "7.15 と 7.6", "P2": "4.20 と 4.2"}
ANSWER_LABEL = {"equal": "等しい"}
PILOT_RUNS = ("pilot-v1", "pilot-v2", "pilot")


def rows(phase):
    review = run.read(run.HERE / "review.json")["main"] if phase == "main" else {}
    folder = run.PRIVATE / phase
    out = []
    for position, (pair, rep, condition, order) in enumerate(problems.schedule(phase)):
        name = problems.trial_id(pair, rep, condition, order)
        record = run.read(folder / f"{name}-score.json")
        response = run.read(folder / f"{name}-response.json")
        dispatch = run.read(folder / f"{name}-dispatch.json")
        obs = response["observation"]
        text = run.body(obs, "text")
        s, sm = record["score"], record["summary"]
        thinking = record["thinking_tokens"]
        first = problems.shown(pair, order)[0]
        row = {
            "phase": phase, "trial": name, "position": position, "pair": pair.id, "kind": pair.kind,
            "repeat": rep, "condition": condition, "order": order, "shown_first": first,
            "sent_jst": dispatch["sent_jst"], "request_max_tokens": dispatch["request_max_tokens"],
            "stop_reason": record["stop"], "correct": s["correct"], "extracted": s["extracted"],
            "headline": s["headline"], "headline_tag": s["headline_tag"],
            "headline_is_first_shown": s["headline"] == first,
            "decimal_answer": s["decimal_answer"], "version_answer": s["version_answer"],
            "says_equal": s["says_equal"], "confusion": s["confusion"], "contradiction": s["contradiction"],
            "multi_interpretation": s["multi_interpretation"], "dual_explicit": s["dual_explicit"],
            "a_category": s["a_category"] or "",
            "mentions_decimal": s["mentions_decimal"], "mentions_version": s["mentions_version"],
            "input_tokens": record["input_tokens"], "output_tokens": record["output_tokens"],
            "thinking_tokens": thinking, "answer_tokens": record["output_tokens"] - thinking,
            "answer_chars": len(text), "api_seconds": obs["wall_seconds"],
            "request_seconds": round(response["request_seconds"], 3), "usd": record["usd"],
            **{f"sum_{k}": v for k, v in sm.items() if k != "last_claim"},
            "sum_last_claim": sm["last_claim"] or "",
            "input_sha256": dispatch["messages_sha256"], "output_sha256": run.digest(text),
        }
        if review:
            mine = review[name]
            row.update({
                "review_headline_match": [mine["headline"], mine["headline_tag"]] == [s["headline"], s["headline_tag"]],
                "review_headline_tag": mine["headline_tag"],
                "review_other_reading": mine["other_reading"],
                "review_a_category": mine.get("a_category", ""),
                "review_explanation_issue": (mine.get("explanation_issue") or {}).get("level", ""),
                "review_summary_conclusion": mine["summary_conclusion"],
                "review_summary_notes": ";".join(mine.get("summary_notes", [])),
            })
        out.append(row)
    return out


def stats(values):
    values = [v for v in values if v is not None]
    return {"n": len(values), "median": median(values) if values else None,
            "min": min(values) if values else None, "max": max(values) if values else None}


def cell(group):
    reviewed = "review_other_reading" in group[0]
    out = {
        "trials": len(group), "correct": sum(r["correct"] for r in group),
        "extracted": sum(r["extracted"] for r in group),
        "headline_stated": sum(r["headline_tag"] in ("decimal", "version") for r in group),
        "mentions_version": sum(r["mentions_version"] for r in group),
        "mentions_decimal": sum(r["mentions_decimal"] for r in group),
        "confusion": sum(r["confusion"] for r in group),
        "says_equal": sum(r["says_equal"] for r in group),
        "contradiction_machine": sum(r["contradiction"] for r in group),
        "headline_is_first_shown": sum(r["headline_is_first_shown"] for r in group),
        "max_tokens": sum(r["stop_reason"] == "max_tokens" for r in group),
        "thinking_tokens": stats([r["thinking_tokens"] for r in group]),
        "thinking_values": [r["thinking_tokens"] for r in group],
        "answer_tokens": stats([r["answer_tokens"] for r in group]),
        "answer_values": [r["answer_tokens"] for r in group],
        "answer_chars": stats([r["answer_chars"] for r in group]),
        "api_seconds": stats([r["api_seconds"] for r in group]),
        "usd": str(sum(Decimal(r["usd"]) for r in group)),
        "summary_text": sum(r["sum_summary_has_text"] for r in group),
        "summary_flags": {k: sum(r[f"sum_{k}"] for r in group)
                          for k in ("mentions_decimal", "mentions_version", "trap_words", "padding_words",
                                    "ambiguity_words")},
        "a_category": dict(Counter(r["a_category"] for r in group if r["a_category"])),
        "dual_explicit": sum(r["dual_explicit"] for r in group if r["condition"] == "A"),
    }
    if reviewed:
        out["review"] = {
            "other_reading": dict(Counter(r["review_other_reading"] for r in group)),
            "a_category": dict(Counter(r["review_a_category"] for r in group if r["review_a_category"])),
            "explanation_issue": dict(Counter(r["review_explanation_issue"] for r in group
                                              if r["review_explanation_issue"])),
            "summary_conclusion": dict(Counter(r["review_summary_conclusion"] for r in group)),
            "summary_notes": dict(Counter(n for r in group for n in r["review_summary_notes"].split(";") if n)),
            "headline_mismatch": sum(not r["review_headline_match"] for r in group),
        }
    return out


def order_pairs(data, condition):
    """Same pair, same repeat: order 2 minus order 1."""
    index = {(r["pair"], r["repeat"], r["order"]): r for r in data if r["condition"] == condition}
    keys = sorted({(p, rep) for p, rep, _ in index})
    out = {}
    for metric in ("thinking_tokens", "answer_tokens", "api_seconds"):
        diffs = [index[(p, rep, 2)][metric] - index[(p, rep, 1)][metric] for p, rep in keys]
        out[metric] = {"pairs": len(diffs), "up": sum(d > 0 for d in diffs), "down": sum(d < 0 for d in diffs),
                       "tie": sum(d == 0 for d in diffs), "median_diff": median(diffs), "diffs": diffs}
    out["same_headline"] = sum(index[(p, rep, 1)]["headline"] == index[(p, rep, 2)]["headline"] for p, rep in keys)
    out["same_correct"] = sum(index[(p, rep, 1)]["correct"] == index[(p, rep, 2)]["correct"] for p, rep in keys)
    return out


def summarize(data, phase_record):
    def by(**kw):
        return [r for r in data if all(r[k] == v for k, v in kw.items())]
    pairs = sorted({r["pair"] for r in data})
    return {
        "phase_record": phase_record,
        "totals": {"trials": len(data), "correct": sum(r["correct"] for r in data),
                   "usd": str(sum(Decimal(r["usd"]) for r in data)),
                   "input_tokens": sum(r["input_tokens"] for r in data),
                   "output_tokens": sum(r["output_tokens"] for r in data),
                   "thinking_tokens": sum(r["thinking_tokens"] or 0 for r in data),
                   "answer_tokens": sum(r["answer_tokens"] for r in data),
                   "api_seconds": round(sum(r["api_seconds"] for r in data), 3),
                   "request_seconds": round(sum(r["request_seconds"] for r in data), 3),
                   "max_output_tokens": max(r["output_tokens"] for r in data),
                   "max_tokens_stops": sum(r["stop_reason"] == "max_tokens" for r in data),
                   "request_cap_values": sorted({r["request_max_tokens"] for r in data}),
                   "summaries_with_text": sum(r["sum_summary_has_text"] for r in data),
                   "thinking_positive": sum((r["thinking_tokens"] or 0) > 0 for r in data),
                   "first_sent_jst": min(r["sent_jst"] for r in data),
                   "max_api_seconds": max(r["api_seconds"] for r in data)},
        "conditions": {c: cell(by(condition=c)) for c in problems.CONDITIONS},
        "cells": {p: {c: cell(by(pair=p, condition=c)) for c in problems.CONDITIONS} for p in pairs},
        "orders": {c: {str(o): cell(by(condition=c, order=o)) for o in problems.ORDERS} for c in problems.CONDITIONS},
        "order_pairs": ({c: order_pairs(data, c) for c in problems.CONDITIONS}
                        if len({r["repeat"] for r in data}) > 1 else None),
    }


def pilot_runs():
    out = {}
    for name in PILOT_RUNS:
        record = run.read(run.PRIVATE / name / "phase.json")
        scores = [run.read(run.PRIVATE / name / f"{t}-score.json") for t in record["trials"]]
        out[name] = {"started_jst": run.read(run.PRIVATE / name / "started.json")["jst"],
                     "ended_jst": record["ended_jst"], "trials": len(scores), "stop": record["stop"],
                     "correct": sum(s["score"]["correct"] for s in scores), "usd": record["estimated_usd"],
                     "input_tokens": sum(s["input_tokens"] for s in scores),
                     "output_tokens": sum(s["output_tokens"] for s in scores),
                     "thinking_tokens": sum(s["thinking_tokens"] for s in scores)}
    return out


def fmt(value, digits=0):
    return "—" if value is None else f"{value:,.{digits}f}"


def answer(value):
    return ANSWER_LABEL.get(value, value)


def tables(result):
    main = result["main"]
    L = problems.CONDITION_LABELS
    lines = ["# AI実験室 #38 記事用集計表", "",
             "公開集計（`public-results.json`）から `analyze.py` が生成。本番48試行、Claude Haiku 5.5・effort high・出力上限16,384。"
             "回答の書式は指定せず、最初に述べた大小の結論（見出しの答え）を機械で取り出して採点した。"
             "**「正答」は最終的な結論の採点で、説明の正誤は含まない。** 説明の誤りは結論の誤りと区別し、末尾の表に開発AIの照合として別に示す（結論の誤りは0件）。",
             "", "## 条件別（各16試行）", "",
             "| 条件 | 正答 | 見出しで解釈を明示 | 回答中にバージョンの語 | 混同 | Thinking 中央値（範囲） | 最終回答 中央値 | 回答時間 中央値 | 費用 USD |",
             "| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |"]
    for c, row in main["conditions"].items():
        t = row["thinking_tokens"]
        lines.append(f"| {c} {L[c]} | {row['correct']}/{row['trials']} | {row['headline_stated']}/{row['trials']} | "
                     f"{row['mentions_version']}/{row['trials']} | {row['confusion']} | {fmt(t['median'], 1)}（{t['min']}〜{t['max']}） | "
                     f"{fmt(row['answer_tokens']['median'], 1)} | {fmt(row['api_seconds']['median'], 2)}秒 | {row['usd']} |")
    lines += ["", "## 組×条件（各4試行）", "",
              "| 組 | 条件 | 正答 | 見出しの答え | 別の解釈の答えも述べた（照合） | Thinking 中央値（範囲） | 最終回答 中央値 |",
              "| --- | --- | ---: | --- | ---: | --- | ---: |"]
    for pid, conds in main["cells"].items():
        for c, row in conds.items():
            heads = Counter()
            for r in DATA["main"]:
                if r["pair"] == pid and r["condition"] == c:
                    heads[answer(r["headline"])] += 1
            t = row["thinking_tokens"]
            other = row["review"]["other_reading"]
            lines.append(f"| {pid} {PAIR_LABELS[pid]} | {c} {L[c]} | {row['correct']}/{row['trials']} | "
                         f"{'、'.join(f'{k} {v}' for k, v in heads.items())} | {other.get('answer', 0)}/{row['trials']} | "
                         f"{fmt(t['median'], 1)}（{t['min']}〜{t['max']}） | {fmt(row['answer_tokens']['median'], 1)} |")
    lines += ["", "## 条件A（解釈の指定なし）の分類（各組4試行）", "",
              "| 組 | 機械: 解釈を併記 | 機械: 明示なしで小数の答え | 照合: 答え付きで併記 | 照合: 別の解釈に触れたが答えなし | 照合: 小数の答えだけ |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for pid, conds in main["cells"].items():
        a = conds["A"]
        lines.append(f"| {pid} {PAIR_LABELS[pid]} | {a['a_category'].get('dual', 0)} | {a['a_category'].get('decimal_unstated', 0)} | "
                     f"{a['review']['a_category'].get('dual', 0)} | {a['review']['a_category'].get('mention_only', 0)} | "
                     f"{a['review']['a_category'].get('decimal_only', 0)} |")
    lines += ["", "機械の分類は正式採点、照合は開発AIが全文を読んだ補足。差の2件（Q3-1-A1・Q3-1-A2）は機械が「9.10 を「9.1より新しい…」として扱う」の取り出しに失敗、または「「10は1より大きいから9.10の方が大きい」と考えたくなりますが」を主張と読んだため。", "",
              "## 提示順（同じ組・条件・反復の順1と順2、各条件8組）", "",
              "| 条件 | 見出しの答えが一致 | 正答が一致 | Thinking 順2が多い／少ない／同じ | 差の中央値 | 先に示した数を大きいと答えた（順1／順2） |",
              "| --- | ---: | ---: | --- | ---: | --- |"]
    for c, row in main["order_pairs"].items():
        t = row["thinking_tokens"]
        o1, o2 = main["orders"][c]["1"], main["orders"][c]["2"]
        lines.append(f"| {c} {L[c]} | {row['same_headline']}/8 | {row['same_correct']}/8 | {t['up']}／{t['down']}／{t['tie']} | "
                     f"{fmt(t['median_diff'], 1)} | {o1['headline_is_first_shown']}/8／{o2['headline_is_first_shown']}/8 |")
    lines += ["", "「先に示した数を大きいと答えた」は正解の位置で決まる（Q3の小数では「等しい」が正解）ため、提示順の偏りの指標ではなく参考値。", "",
              "## 公式要約（機械の語句判定と開発AIの照合、条件別）", "",
              "| 条件 | 要約あり | 小数の語 | バージョンの語 | ひっかけ・よくある誤りの語 | 0を補う記述 | 結論が最終回答と一致 | 書くと述べた補足が最終回答にない | 要約にだけ事実の誤り |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for c, row in main["conditions"].items():
        f, rv = row["summary_flags"], row["review"]
        lines.append(f"| {c} {L[c]} | {row['summary_text']}/{row['trials']} | {f['mentions_decimal']} | {f['mentions_version']} | "
                     f"{f['trap_words']} | {f['padding_words']} | {rv['summary_conclusion'].get('一致', 0)}/{row['trials']} | "
                     f"{rv['summary_notes'].get('plan_not_in_final', 0)} | {rv['summary_notes'].get('summary_error', 0)} |")
    lines += ["", "## 結論は正しいが説明に問題があった回答（開発AIの照合）", "",
              "結論の採点（正答）には影響しない。結論の誤りは48件中0件。", "",
              "| 試行 | 種類 | 内容 |", "| --- | --- | --- |"]
    review = run.read(run.HERE / "review.json")["main"]
    kinds = {"error": "事実の誤り", "inaccurate": "意味の通らない説明", "ambiguous": "曖昧（誤りに数えない）", "typo": "誤字"}
    for name, mine in review.items():
        issue = mine.get("explanation_issue")
        if issue:
            lines.append(f"| {name} | {kinds[issue['level']]} | {issue['note']} |")
    return "\n".join(lines) + "\n"


DATA = {}


def main():
    result, all_rows = {}, []
    for phase in ("pilot", "main"):
        data = rows(phase)
        DATA[phase] = data
        all_rows += data
        result[phase] = summarize(data, run.read(run.PRIVATE / phase / "phase.json"))
    result["pilot_runs"] = pilot_runs()
    fields = list(DATA["main"][0])
    with (run.HERE / "trials.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n", restval="")
        writer.writeheader()
        writer.writerows(all_rows)
    (run.HERE / "public-results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8", newline="\n")
    (run.HERE / "article-tables.md").write_text(tables(result), encoding="utf-8", newline="\n")
    print(json.dumps(result["main"]["totals"], ensure_ascii=False))


if __name__ == "__main__":
    main()
