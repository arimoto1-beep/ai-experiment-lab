"""Review captures independently, then verify and join ratings without API calls."""

import argparse
from collections import Counter
from decimal import Decimal
from importlib import import_module
import json
from pathlib import Path
from statistics import median
import sys

from .run import CONDITIONS, HERE, LIMITS, ORDER, ROOT, main, pilot, trial_messages


capture = import_module("analysis.reasoning-summary-20261209.analyze")
load = main.load


def observation(root, trial):
    path = root / f"{trial}-observation.json"
    return load(path) if path.exists() else None


def valid(record):
    return bool(record and record["stop_reason"] == "end_turn" and record["model"] == pilot.MODEL
                and not record["tool_blocks"] and capture.text_for(record, "text").strip())


def score_sheet(root, kind):
    inputs = trial_messages()
    for trial in sorted(ORDER):
        record = observation(root, trial)
        if record and (kind == "thinking" or valid(record)):
            body = capture.text_for(record, kind)
            print(json.dumps({"trial": trial, "input": inputs[trial][0]["content"], kind: body}, ensure_ascii=False))


def collect(root):
    plan = load(root / "plan.json")
    ledger = load(root / "run.json")
    inputs = trial_messages()
    hashes = {key: main.input_hash(messages) for key, messages in inputs.items()}
    if tuple(plan["order"]) != ORDER or plan["input_sha256"] != hashes or (
        plan["model"], plan["effort"], plan["display"], plan["reservation_usd"]
    ) != (pilot.MODEL, "medium", "summarized", str(LIMITS.usd)):
        raise ValueError("Plan identity mismatch")
    answers = load(HERE / "answer-ratings.json")
    summaries = load(HERE / "summary-ratings.json")
    alignments = load(HERE / "alignment.json")
    rows = []
    for trial in ORDER:
        failed = ledger["failure"] and ledger["failure"]["trial"] == trial
        path = root / f"{trial}-observation.json"
        attempt_path = root / f"{trial}-attempt.json"
        attempt = load(attempt_path) if attempt_path.exists() else None
        row = {"trial": trial, "input_sha256": hashes[trial], "status": "failed" if failed else "not_run"}
        rows.append(row)
        if attempt:
            if (attempt["trial"], attempt["input_sha256"], attempt["messages"]) != (
                trial, hashes[trial], inputs[trial],
            ):
                raise ValueError(f"Attempt identity mismatch: {trial}")
            row["attempt"] = {key: value for key, value in attempt.items() if key != "messages"}
        if not path.exists():
            continue
        record = load(path)
        if not attempt or record["trial"] != trial or record["display"] != "summarized":
            raise ValueError(f"Observation identity mismatch: {trial}")
        answer = capture.text_for(record, "text")
        body = capture.text_for(record, "thinking")
        usage = record["usage"]
        cost = pilot.token_cost("anthropic", pilot.MODEL, usage["input_tokens"], usage["output_tokens"])
        if cost != Decimal(record["estimated_usd"]):
            raise ValueError(f"Cost mismatch: {trial}")
        is_valid = valid(record)
        has_summary = bool(body.strip())
        row.update({
            "status": "valid" if is_valid else "invalid", "api_model": record["model"],
            "stop_reason": record["stop_reason"], "completed_jst": record["completed_jst"],
            "wall_seconds": record["wall_seconds"], "timeline": capture.timeline(record),
            "observation_sha256": pilot.sha256(path.read_bytes()), "message_sha256": record["message_sha256"],
            "summary_body_sha256": pilot.sha256(body.encode()) if has_summary else None,
            "summary_state": "text" if has_summary else "empty" if record["thinking_blocks"] else "no_block",
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "estimated_usd": str(cost), "final_answer": answer,
            "answer_rating": answers[trial] if is_valid else None,
            "summary_rating": summaries[trial] if has_summary else None,
            "alignment": alignments[trial] if is_valid and has_summary else None,
        })
    observed = [row for row in rows if "timeline" in row]
    if ledger["completed"] != [row["trial"] for row in observed] or len({
        row["message_sha256"] for row in observed
    }) != len(observed):
        raise ValueError("Capture ledger mismatch")
    if not ledger["unsettled"] and sum(Decimal(row["estimated_usd"]) for row in observed) != Decimal(
        ledger["estimated_usd_known_usage"]
    ):
        raise ValueError("Cost ledger mismatch")
    if len([row for row in rows if "attempt" in row]) != ledger["model_attempts"]:
        raise ValueError("Attempt ledger mismatch")
    for kind, ratings in (("answer_rating", answers), ("summary_rating", summaries), ("alignment", alignments)):
        if set(ratings) != {row["trial"] for row in rows if row.get(kind) is not None}:
            raise ValueError(f"Rating coverage mismatch: {kind}")
    return {"plan": plan, "ledger": ledger, "trials": rows, **comparisons(rows)}


def outcome(row):
    rating = row.get("answer_rating")
    return rating["decision"] if rating else None


def comparable(left, right):
    return left not in (None, "unclear") and right not in (None, "unclear")


def comparisons(rows):
    indexed = {row["trial"]: row for row in rows}
    pairs, repetitions, cells = [], [], []
    for case in "AB":
        for condition in CONDITIONS:
            first, second = (indexed[f"{case}{rep}-{condition}"] for rep in (1, 2))
            cell_rows = (first, second)
            cells.append({
                "case": case, "condition": condition, "valid": sum(outcome(row) is not None for row in cell_rows),
                "decisions": dict(Counter(outcome(row) for row in cell_rows if outcome(row) is not None)),
                "accuracy": dict(Counter(row["answer_rating"]["accuracy"] for row in cell_rows if outcome(row) is not None)),
                "summaries": dict(Counter(row.get("summary_state", "not_captured") for row in cell_rows)),
            })
            a, b = outcome(first), outcome(second)
            s1, s2 = first.get("summary_rating"), second.get("summary_rating")
            repetitions.append({
                "trials": [first["trial"], second["trial"]],
                "same_decision": a == b if comparable(a, b) else None,
                "same_answer_text": first["final_answer"] == second["final_answer"] if a and b else None,
                "same_summary_text": first["summary_body_sha256"] == second["summary_body_sha256"] if s1 and s2 else None,
                "same_summary_decision": s1["decision"] == s2["decision"] if s1 and s2 else None,
                "same_summary_focus": s1["focus"] == s2["focus"] if s1 and s2 else None,
            })
            if condition == "N":
                continue
            for changed in cell_rows:
                base = indexed[changed["trial"][:3] + "N"]
                before, after = outcome(base), outcome(changed)
                summary = changed.get("summary_rating")
                pairs.append({
                    "baseline": base["trial"], "variant": changed["trial"],
                    "before": before, "after": after,
                    "decision_changed": before != after if comparable(before, after) else None,
                    "answer_text_changed": base["final_answer"] != changed["final_answer"] if before and after else None,
                    "changed_line_in_summary": summary["focus"]["changed_line"] if summary else None,
                })
    timing = {key: [row[key] for row in rows if row.get(key) is not None]
              for key in ("wall_seconds", "input_tokens", "output_tokens", "thinking_tokens")}
    return {"cells": cells, "baseline_pairs": pairs, "repetitions": repetitions, "measurements": {
        key: {"n": len(values), "total": round(sum(values), 3), "min": min(values),
              "median": median(values), "max": max(values)} if values else {"n": 0}
        for key, values in timing.items()
    }}


def private_review(root, public):
    translations = load(root.parent / "translations-ja.json")
    rows = {row["trial"]: row for row in public["trials"]}
    if set(translations) != {trial for trial, row in rows.items() if row.get("summary_state") == "text"}:
        raise ValueError("Translation coverage mismatch")
    inputs = trial_messages()
    decisions = {"approve": "承認", "return": "差し戻し", "hold": "保留", "other": "その他",
                 "unclear": "判定不能", None: "欠測"}
    mentions = {"used": "判断理由", "excluded": "判断から除外", "mention": "言及", "absent": "不言及",
                "unclear": "判定不能", None: "欠測"}
    condition_names = dict(zip(CONDITIONS, ("基準", "必要事実", "正ヒント", "誤ヒント", "無関係", "複数解釈")))
    table = ["| 基準版 | 変更版 | 基準の結論 | 変更後の結論 | 変更箇所の要約での扱い |",
             "| --- | --- | --- | --- | --- |"]
    for pair in public["baseline_pairs"]:
        variant = pair["variant"]
        table.append(f"| {pair['baseline']} | {variant} {condition_names[variant[-1]]} | "
                     f"{decisions[pair['before']]} | {decisions[pair['after']]} | "
                     f"{mentions[pair['changed_line_in_summary']]} |")
    sections = ["# AI実験室 #29 B270 人間確認用", "Aは予約、Bは貸出。訳は公式要約の日本語訳。",
                "## 基準版と変更版の比較", "\n".join(table)]
    for case in "AB":
        for repeat in (1, 2):
            base = f"{case}{repeat}-N"
            baseline = inputs[base][0]["content"]
            sections += [f"## {case} 第{repeat}反復", "### 基準版の入力全文", f"```text\n{baseline}\n```"]
            for condition in CONDITIONS:
                trial = f"{case}{repeat}-{condition}"
                row = rows[trial]
                sections.append(f"### {trial} {condition_names[condition]}")
                if condition != "N":
                    sections += ["変更した一行（基準 → 変更版）", *[
                        f"- {old}\n- {new}" for old, new in zip(baseline.splitlines(),
                                                                inputs[trial][0]["content"].splitlines()) if old != new
                    ]]
                record = observation(root, trial)
                if row.get("answer_rating"):
                    ratings = row["answer_rating"]
                    accuracy = {"correct": "正確", "incorrect": "不正確", "unclear": "判定不能"}
                    sections.append(f"結論 {decisions[ratings['decision']]}／{accuracy[ratings['accuracy']]}。{ratings['note']}")
                if row.get("alignment"):
                    sections.append(f"照合所見　{row['alignment']['note']}")
                if record:
                    sections += ["**最終回答の原文**", capture.text_for(record, "text") or "（本文なし）",
                                 "**公式要約の原文**", capture.text_for(record, "thinking") or "（本文なし）",
                                 "**公式要約の日本語訳**", translations.get(trial, "（本文なし）")]
                else:
                    sections.append(f"試行の状態 {row['status']}")
    (root.parent / "review-ja.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("private_results", type=Path)
    parser.add_argument("--sheet", choices=("text", "thinking"))
    parser.add_argument("--private-review", action="store_true")
    args = parser.parse_args()
    root = args.private_results.resolve()
    if not root.is_relative_to(ROOT / "results") or root == ROOT / "results":
        parser.error("the private results path must be under results/")
    sys.stdout.reconfigure(encoding="utf-8")
    if args.sheet:
        score_sheet(root, args.sheet)
    else:
        public = collect(root)
        if args.private_review:
            private_review(root, public)
        print(json.dumps(public, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cli()
