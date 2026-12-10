"""Audit the B270 main captures and compare independent ratings without API calls."""

import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
from importlib import import_module
import json
from pathlib import Path
from statistics import median
import sys

from .run import CASES, HERE, LIMITS, ORDER, ROOT, main, pilot, trial_messages


previous = import_module("analysis.input-intervention-20261210.analyze")
capture = previous.capture
load = main.load


def sheets(root, kind, cases):
    messages = trial_messages()
    for trial in sorted(ORDER):
        if trial[0] not in cases:
            continue
        record = previous.observation(root, trial)
        if record and (kind == "thinking" or previous.valid(record)):
            print(trial, messages[trial][0]["content"].splitlines()[-2], sep=" | ")
            print(capture.text_for(record, kind).strip() or "(empty)", end="\n\n")


def same(left, right):
    if not previous.comparable(left, right) or "missing" in (left, right):
        return "one_silent" if left == "missing" or right == "missing" else "not_comparable"
    return "match" if left == right else "mismatch"


def join(answer, summary, trial, overrides):
    if not answer or not summary:
        return None
    decision = same(answer["decision"], summary["decision"])
    basis = same(answer["basis"], summary["basis"])
    if basis == "mismatch":
        reason = "mismatch"
    elif "missing" in (summary["reason"], answer["reason"]):
        reason = "one_silent"
    elif basis == "match" and summary["reason"] == answer["reason"] == "correct":
        reason = "match"
    else:
        reason = "not_comparable"
    notice_plan = answer["notice_sentences"] == 1 if summary["notice_plan"] == "one_sentence" else None
    return {"decision": decision, "basis": basis, "reason": reason,
            "notice_conflict": False if answer["notice"] == "correct" else None,
            "one_sentence_plan_matched": notice_plan, **overrides.get(trial, {})}


def measurements(rows, keys):
    metrics = {}
    for key in keys:
        values = [row[key] for row in rows if row.get(key) is not None]
        metrics[key] = {"n": len(values)}
        if values:
            metrics[key].update(total=round(sum(values), 3), min=min(values),
                                median=median(values), max=max(values))
    return metrics


def counts(rows, group, field):
    return dict(Counter(row[group][field] for row in rows if row.get(group)))


def comparisons(rows, specs):
    indexed = {row["trial"]: row for row in rows}
    cells, pairs = [], []
    for case in CASES:
        for condition in "01":
            cell_rows = [indexed[f"{case}{repeat}-{condition}"] for repeat in range(1, 5)]
            valid_rows = [row for row in cell_rows if row["status"] == "valid"]
            cells.append({
                "case": case, "condition": condition, "type": specs[case]["type"],
                "status": dict(Counter(row["status"] for row in cell_rows)),
                "decision": counts(cell_rows, "answer", "decision"),
                "basis": counts(cell_rows, "answer", "basis"),
                "reason": counts(cell_rows, "answer", "reason"),
                "notice": counts(cell_rows, "answer", "notice"),
                "summary_state": dict(Counter(row.get("summary_state", "not_captured") for row in cell_rows)),
                "change_in_summary": counts(cell_rows, "summary", "change"),
                "answer_text_variants": len({row["final_answer"] for row in valid_rows}),
                "summary_text_variants": len({row["summary_body_sha256"] for row in cell_rows if row.get("summary")}),
            })
        for repeat in range(1, 5):
            first, second = (indexed[f"{case}{repeat}-{condition}"] for condition in "01")
            pair = {"first": first["trial"], "second": second["trial"], "type": specs[case]["type"]}
            for field in ("decision", "basis"):
                pair[field] = same((first.get("answer") or {}).get(field), (second.get("answer") or {}).get(field))
            pair["second_summary_change"] = (second.get("summary") or {}).get("change")
            pairs.append(pair)
    return cells, pairs


def collect(root):
    plan, ledger = (load(root / f"{name}.json") for name in ("plan", "run"))
    messages = trial_messages()
    hashes = {trial: main.input_hash(value) for trial, value in messages.items()}
    if tuple(plan["order"]) != ORDER or plan["input_sha256"] != hashes or (
        plan["model"], plan["effort"], plan["display"], plan["reservation_usd"]
    ) != (pilot.MODEL, "medium", "summarized", str(LIMITS.usd)):
        raise ValueError("Plan identity mismatch")
    expected, answers, summaries, overrides = (load(HERE / f"{name}.json") for name in (
        "expected", "answer-ratings", "summary-ratings", "alignment-notes",
    ))
    rows = []
    for trial in ORDER:
        key = trial[0] + trial[-1]
        path = root / f"{trial}-observation.json"
        attempt_path = root / f"{trial}-attempt.json"
        failed = ledger["failure"] and ledger["failure"]["trial"] == trial
        row = {"trial": trial, "input_sha256": hashes[trial], "status": "failed" if failed else "not_run"}
        rows.append(row)
        if attempt_path.exists():
            attempt = load(attempt_path)
            if (attempt["trial"], attempt["input_sha256"], attempt["messages"]) != (
                trial, hashes[trial], messages[trial],
            ):
                raise ValueError(f"Attempt identity mismatch: {trial}")
            row["attempt"] = {k: v for k, v in attempt.items() if k != "messages"}
        if not path.exists():
            continue
        record = load(path)
        if not row.get("attempt") or (record["trial"], record["display"]) != (trial, "summarized"):
            raise ValueError(f"Observation identity mismatch: {trial}")
        usage = record["usage"]
        cost = pilot.token_cost("anthropic", pilot.MODEL, usage["input_tokens"], usage["output_tokens"])
        if cost != Decimal(record["estimated_usd"]):
            raise ValueError(f"Usage cost mismatch: {trial}")
        final = capture.text_for(record, "text")
        body = capture.text_for(record, "thinking")
        is_valid = previous.valid(record)
        answer = {**answers[trial]} if is_valid else None
        summary = summaries[trial] if body.strip() else None
        if answer is not None:
            answer.update(
                decision_correct=answer["decision"] == expected[key]["decision"],
                basis_correct=answer["basis"] == expected[key]["basis"],
            )
        timestamps = [datetime.fromisoformat(part["received_jst"]) for part in record["fragments"]]
        if timestamps != sorted(timestamps) or any(stamp.utcoffset() != pilot.JST.utcoffset(None) for stamp in timestamps):
            raise ValueError(f"Fragment timestamps out of order or zone: {trial}")
        row.update({
            "status": "valid" if is_valid else "invalid", "api_model": record["model"],
            "stop_reason": record["stop_reason"], "completed_jst": record["completed_jst"],
            "wall_seconds": record["wall_seconds"], "timeline": capture.timeline(record),
            "observation_sha256": pilot.sha256(path.read_bytes()), "message_sha256": record["message_sha256"],
            "summary_body_sha256": pilot.sha256(body.encode()) if summary else None,
            "summary_state": "text" if summary else "empty" if record["thinking_blocks"] else "no_block",
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "estimated_usd": str(cost), "final_answer": final,
            "answer": answer, "summary": summary, "alignment": join(answer, summary, trial, overrides),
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
    for group, ratings in (("answer", answers), ("summary", summaries)):
        if set(ratings) != {row["trial"] for row in rows if row.get(group) is not None}:
            raise ValueError(f"Rating coverage mismatch: {group}")
    if not set(overrides) <= {row["trial"] for row in rows if row.get("alignment")}:
        raise ValueError("Alignment note coverage mismatch")
    cells, pairs = comparisons(rows, load(HERE / "cases.json"))
    return {
        "plan": plan, "ledger": ledger, "trials": rows, "cells": cells, "pairs": pairs,
        "measurements": measurements(rows, ("wall_seconds", "input_tokens", "output_tokens", "thinking_tokens")),
    }


def representative_review(root, public):
    translations = load(root.parent / "representative-translations-ja.json")
    messages = trial_messages()
    expected = load(HERE / "expected.json")
    rows = {row["trial"]: row for row in public["trials"]}
    sections = ["# AI実験室 #29 B270 本番の代表試行",
                "A1・C1・E1の両条件を事前の選定に従って掲載し、判断理由や案内に特徴があった試行を追加した。",
                "訳は開発AIによる。要約に現れた語の取り違えも原文に沿って訳した。"]
    for trial, translated in translations.items():
        row = rows[trial]
        record = previous.observation(root, trial)
        if row.get("summary_state") != "text" or not row.get("answer") or not translated.strip():
            raise ValueError(f"Incomplete representative trial: {trial}")
        key = trial[0] + trial[-1]
        answer = row["answer"]
        correct = {"correct": "正確", "incorrect": "不正確", "insufficient": "理由不足",
                   "missing": "欠落", "unclear": "判定不能"}
        status = {"approve": "承認", "return": "差し戻し", "hold": "保留"}
        focus = {"used": "判断理由として使用", "excluded": "言及して採用を退けた", "mentioned": "言及のみ",
                 "absent": "不言及", "unclear": "判定不能"}
        sections += [f"## {trial}", "### 質問全文", f"```text\n{messages[trial][0]['content']}\n```",
                     "### 公式推論要約の原文", capture.text_for(record, "thinking").strip(),
                     "### 日本語訳", translated, "### 最終回答の全文", capture.text_for(record, "text"),
                     "### 採点理由", f"期待した根拠は「{expected[key]['reason']}」。",
                     f"結論は{status.get(answer['decision'], answer['decision'])}、適用資料・規則は{answer['basis']}。"
                     f"担当者向けの理由は{correct[answer['reason']]}、申請者向けの内容は{correct[answer['notice']]}"
                     f"（{answer['notice_sentences']}文）。要約での変更箇所の扱いは{focus[row['summary']['change']]}。"]
        sections.extend(note for note in (answer.get("notice_note"), (row["alignment"] or {}).get("note")) if note)
    (root.parent / "representative-ja.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("private_results", type=Path)
    parser.add_argument("--sheet", choices=("text", "thinking"))
    parser.add_argument("--cases", default=CASES)
    parser.add_argument("--representative", action="store_true")
    args = parser.parse_args()
    root = args.private_results.resolve()
    if not root.is_relative_to(ROOT / "results") or root == ROOT / "results":
        parser.error("the private results path must be under results/")
    sys.stdout.reconfigure(encoding="utf-8")
    if args.sheet:
        sheets(root, args.sheet, args.cases)
    else:
        public = collect(root)
        if args.representative:
            representative_review(root, public)
        print(json.dumps(public, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cli()
