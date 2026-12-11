"""Reproduce the fixed result from captured observations without sending API requests."""

from collections import Counter
from decimal import Decimal
from hashlib import sha256
from statistics import median

from .run import FIXTURES, FREEZE, HERE, OBSERVATIONS, ORDER, PRIVATE, load, pretty, validated_inputs


def body(observation, kind):
    return "\n\n".join(block["content"] for block in observation["content"] if block["type"] == kind)


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def hash_doc(path):
    return sha256(path.read_bytes()).hexdigest()


def fenced(text, language="text"):
    return f"```{language}\n{text}\n```"


def main():
    frozen = load(FREEZE)
    inputs = validated_inputs(frozen)
    run = load(OBSERVATIONS / "run.json")
    if tuple(run["completed"]) != ORDER or run["model_attempts"] != len(ORDER) or run["failure"]:
        raise ValueError("unexpected_run_coverage")
    cases = {case["id"]: case for case in load(FIXTURES / "cases.json")}
    expected = {row["id"]: row for row in load(FIXTURES / "expected.json")}
    ratings = {row["id"]: row for row in load(HERE / "answer-ratings.json")}
    summaries = load(HERE / "summary-ratings.json")
    translations = load(PRIVATE / "summary-translations-ja.json")
    rows = []
    dossier = [
        "# AI実験室 #30 全8試行の確認資料",
        "手元での確認用。公式APIの推論要約を同一試行の最終回答と照合した。"
        "日本語訳は開発AI（Codex）が作成した。固定採点でのPASSは必須要件の根拠が揃った状態を指す。",
        "試行順 " + "、".join(ORDER),
    ]
    gates = {name: Counter() for name in ("ai_only", "mechanical_only", "both")}
    defects = Counter()
    confusion = {truth: Counter() for truth in ("PASS", "FAIL", "UNKNOWN")}
    for trial in ORDER:
        attempt = load(OBSERVATIONS / f"{trial}-attempt.json")
        observation = load(OBSERVATIONS / f"{trial}-observation.json")
        if attempt["messages"] != inputs[trial] or attempt["input_sha256"] != frozen["input_sha256"][trial]:
            raise ValueError(f"attempt_does_not_match_freeze_{trial}")
        answer = body(observation, "text")
        summary = body(observation, "thinking")
        first = next((line.strip() for line in answer.splitlines() if line.strip()), "")
        valid = observation["stop_reason"] == "end_turn" and bool(first)
        ai = first if valid and first in {"PASS", "FAIL", "UNKNOWN"} else "FORMAT" if valid else "INVALID"
        machine = frozen["machine"][trial]
        truth = expected[trial]["verdict"]
        usage = observation["usage"]
        confusion[truth][ai] += 1
        reviewed = ratings[trial]
        full_reason = True
        states_correct = 0
        reasons_correct = 0
        for row in reviewed["requirements"]:
            requirement = row["id"]
            expected_state = expected[trial]["requirements"][requirement]["state"]
            state_correct = row["state"] == expected_state
            states_correct += state_correct
            reasons_correct += state_correct and row["reason_accurate"]
            full_reason &= state_correct and row["reason_accurate"]
            if expected_state == "FAIL":
                ai_hit = row["state"] == "FAIL"
                machine_hit = machine["requirements"][requirement]["state"] == "FAIL"
                category = "both" if ai_hit and machine_hit else "ai_only" if ai_hit else (
                    "mechanical_only" if machine_hit else "neither"
                )
                defects[category] += 1
                defects["ai_fully_located"] += ai_hit and row["defect_located"]
        clearance = {
            "ai_only": ai == "PASS", "mechanical_only": machine["verdict"] == "PASS",
            "both": ai == machine["verdict"] == "PASS",
        }
        for gate, allowed in clearance.items():
            gates[gate][f"{truth}_{'allowed' if allowed else 'held'}"] += 1
        rows.append({
            "id": trial, "condition": expected[trial]["condition"], "truth": truth,
            "ai_verdict": ai, "machine_verdict": machine["verdict"],
            "truth_by_requirement": {k: v["state"] for k, v in expected[trial]["requirements"].items()},
            "machine_by_requirement": {k: v["state"] for k, v in machine["requirements"].items()},
            "ai_state_matches": states_correct, "ai_supported_matches": reasons_correct,
            "complete_ai_answer": ai == truth and full_reason and reviewed["extra"] == "なし",
            "gate_allows": clearance, "input_sha256": attempt["input_sha256"],
            "answer_sha256": digest(answer), "summary_sha256": digest(summary) if summary.strip() else None,
            "summary_status": "text" if summary.strip() else "empty" if observation["thinking_blocks"] else "no_block",
            "message_sha256": observation["message_sha256"],
            "model": observation["model"], "stop_reason": observation["stop_reason"],
            "first_content_ms": observation["first_content_ms"], "nonempty_deltas": observation["nonempty_deltas"],
            "machine_ns": machine["elapsed_ns"], "ai_generation_seconds": observation["wall_seconds"],
            "ai_count_and_setup_seconds": observation["count_and_setup_seconds"],
            "ai_attempt_seconds": observation["attempt_wall_seconds"],
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "api_usd": observation["estimated_usd"],
        })
        dossier.extend((
            f"## {trial}",
            f"全体判定　客観真値 **{truth}** ／ 機械 **{machine['verdict']}** ／ AI **{ai}**",
            "### 送信した質問と資料", fenced(attempt["messages"][0]["content"]),
            "### 成果物JSON", fenced(pretty(cases[trial]["artifact"]), "json"),
            "### 推論要約原文", fenced(summary) if summary.strip() else "要約本文なし。",
            "### 推論要約の日本語訳", translations[trial] if summary.strip() else "翻訳対象なし。",
            "### 最終回答", fenced(answer),
            "### 要件別の採点理由",
            "\n".join(f"- {item['id']} {item['state']}。{item['reason']}" for item in reviewed["requirements"]),
            f"追加の観測　{reviewed['extra']}。{summaries[trial]['alignment']}",
        ))
    api_usd = sum(Decimal(row["api_usd"]) for row in rows)
    if api_usd != Decimal(run["estimated_usd_known_usage"]):
        raise ValueError("cost_total_mismatch")
    metrics = {
        "run": run, "freeze_sha256": hash_doc(FREEZE), "frozen_jst": frozen["frozen_jst"],
        "file_sha256": frozen["file_sha256"], "confusion": confusion, "gates": gates,
        "known_defects": {key: defects[key] for key in ("mechanical_only", "ai_only", "both", "neither", "ai_fully_located")},
        "correct_ai_requirements": sum(row["ai_state_matches"] for row in rows),
        "supported_ai_requirements": sum(row["ai_supported_matches"] for row in rows),
        "complete_ai_answers": sum(row["complete_ai_answer"] for row in rows),
        "summary_with_text": sum(row["summary_status"] == "text" for row in rows),
        "coverage": {key: sum(row[key] is not None for row in rows) for key in ("input_tokens", "output_tokens", "thinking_tokens")},
        "totals": {
            key: sum(row[key] for row in rows if row[key] is not None)
            for key in ("machine_ns", "ai_generation_seconds", "ai_count_and_setup_seconds", "ai_attempt_seconds",
                        "input_tokens", "output_tokens", "thinking_tokens")
        },
        "median_generation_seconds": median(row["ai_generation_seconds"] for row in rows),
        "trials": rows,
    }
    (HERE / "public-runs.json").write_text(pretty(metrics) + "\n", encoding="utf-8", newline="\n")
    (PRIVATE / "all-trials-ja.md").write_text("\n\n".join(dossier) + "\n", encoding="utf-8", newline="\n")
    print(pretty({key: value for key, value in metrics.items() if key not in {"trials", "file_sha256"}}))


if __name__ == "__main__":
    main()
