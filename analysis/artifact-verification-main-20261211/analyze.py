"""Summarize captured B148 main runs and materialize the private review dossier."""

from collections import Counter, defaultdict
from decimal import Decimal
from statistics import median

from .grading import body, gates, parse
from .run import FIXTURES, FREEZE, HERE, OBSERVATIONS, PRIVATE, capture, digest, load, pretty, validated_inputs


def fenced(text, lang="text"):
    return f"```{lang}\n{text}\n```"


def checksum(text):
    return capture.sha256(text.encode("utf-8"))


def review_view():
    """Inspect answers and summaries separately, without using a model."""
    rows = []
    for case in load(FIXTURES / "cases.json"):
        trial = case["id"]
        path = OBSERVATIONS / f"{trial}-observation.json"
        if path.is_file():
            observation = load(path)
            rows.append((trial, case["variant"], observation))
    return rows


def analyze():
    frozen = load(FREEZE)
    inputs = validated_inputs(frozen)
    run = load(OBSERVATIONS / "run.json")
    cases = {case["id"]: case for case in load(FIXTURES / "cases.json")}
    expected = {row["id"]: row for row in load(FIXTURES / "expected.json")}
    annotations = load(HERE / "observations.json")
    translations = load(PRIVATE / "representative-translations-ja.json")
    if run["model_attempts"] > len(inputs) or set(annotations) != set(run["completed"]):
        raise ValueError("review_coverage_mismatch")
    scored = []
    group_stats = defaultdict(Counter)
    method_stats = defaultdict(Counter)
    outside_counts = Counter()
    answers = ["# 本番36試行の手元確認資料"]
    reps = ["# 記事化用の代表試行 原文と日本語訳"]
    for trial in frozen["order"]:
        case, truth = cases[trial], expected[trial]
        base, ext = frozen["machine"][trial], frozen["expanded"][trial]
        real = trial in run["completed"]
        obs = load(OBSERVATIONS / f"{trial}-observation.json") if real else None
        answer = body(obs, "text") if real else ""
        summary = body(obs, "thinking") if real else ""
        valid = real and obs["stop_reason"] == "end_turn" and bool(answer.strip())
        ai = parse(answer, valid)
        if not real:
            ai["verdict"] = "NOT_RUN"
        rating = annotations.get(trial, {})
        flags = rating.get("flags", [])
        scope_gated = {**ai, "notes": []}
        allowed = gates(scope_gated, base, ext, outside_concern="outside_concern" in flags)
        scores = {}
        for requirement, key in truth["requirements"].items():
            found = ai["requirements"].get(requirement, {"state": "UNCHECKED", "reason": ""})
            scores[requirement] = {
                "truth": key["state"], "current": base["requirements"][requirement]["state"],
                "expanded": ext["requirements"][requirement]["state"], "ai": found["state"] if valid else "UNAVAILABLE",
                "grounded": (valid and found["state"] == key["state"] and bool(found["reason"])
                             and requirement not in rating.get("wrong_or_insufficient_basis", [])),
            }
        states_match = sum(s["ai"] == s["truth"] for s in scores.values())
        grounded = sum(s["grounded"] for s in scores.values())
        overall = truth["verdict"]
        for key in (case["group"], case["variant"], "all"):
            stats = group_stats[key]
            stats["planned"] += 1
            stats["valid"] += valid
            stats["verdict_match"] += ai["verdict"] == overall
            stats[f"{overall}_as_{ai['verdict']}"] += 1
            stats["requirement_matches"] += states_match
            stats["requirement_grounded"] += grounded
            stats["requirement_total"] += len(scores)
            stats["summaries"] += bool(summary.strip())
            for flag in flags:
                stats[flag] += 1
        for key, passed in allowed.items():
            method_stats[key][f"{overall}_{'allowed' if passed else 'held'}"] += 1
        for requirement, score in scores.items():
            if score["truth"] == "FAIL":
                ai_hit, base_hit = score["ai"] == "FAIL", score["current"] == "FAIL"
                outcome = ("both" if base_hit else "ai_only") if ai_hit else ("current_only" if base_hit else "neither")
                outside_counts[outcome] += 1
                outside_counts["expanded_hit"] += score["expanded"] == "FAIL"
                outside_counts[f"{requirement}_{outcome}"] += 1
        row = {
            "id": trial, "topic": case["topic"], "group": case["group"], "condition": case["variant"],
            "truth": overall, "reviewer": ai["verdict"], "current": base["verdict"], "expanded": ext["verdict"],
            "required": scores, "gate_pass": allowed, "notes": rating,
            "answer_format_other_lines": len(ai["other"]), "answer_format_duplicates": ai["duplicates"],
            "summary_status": "text" if summary.strip() else "empty" if real and obs["thinking_blocks"] else (
                "no_block" if real else "not_received"
            ),
            "current_ns": base["elapsed_ns"], "expanded_ns": ext["elapsed_ns"],
            "input_sha256": frozen["input_sha256"][trial],
        }
        if real:
            attempt = load(OBSERVATIONS / f"{trial}-attempt.json")
            if attempt["messages"] != inputs[trial] or attempt["input_sha256"] != row["input_sha256"]:
                raise ValueError(f"sent_input_mismatch_{trial}")
            usage = obs["usage"]
            row.update({
                "answer_sha256": checksum(answer), "summary_sha256": checksum(summary) if summary.strip() else None,
                "message_sha256": obs["message_sha256"], "model": obs["model"], "stop_reason": obs["stop_reason"],
                "first_content_ms": obs["first_content_ms"], "nonempty_deltas": obs["nonempty_deltas"],
                "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
                "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
                "api_usd": obs["estimated_usd"], "generation_seconds": obs["wall_seconds"],
                "count_and_setup_seconds": obs["count_and_setup_seconds"], "attempt_seconds": obs["attempt_wall_seconds"],
            })
        scored.append(row)
        section = [
            f"## {trial} {case['variant']}", f"真値 **{overall}** ／ 現行 **{base['verdict']}** ／ 拡張 **{ext['verdict']}** ／ AI **{ai['verdict']}**",
            "### 質問・成果物・参照資料", fenced(inputs[trial][0]["content"]),
            "### 推論要約原文", fenced(summary) if summary.strip() else "要約本文なし。",
        ]
        if trial in translations:
            section += ["### 推論要約の日本語訳", translations[trial]]
        section += [
            "### 最終回答原文", fenced(answer) if answer else "回答未取得。",
            "### 事前正解と採点", "\n".join(
                f"- {key} 事前 {item['state']} ／ AI {scores[key]['ai']}。{item['reason']}"
                for key, item in truth["requirements"].items()
            ),
            rating.get("note", ""),
        ]
        answers.extend(section)
        if trial in translations:
            reps.extend(section)

    api_sum = sum(Decimal(row["api_usd"]) for row in scored if "api_usd" in row)
    if api_sum != Decimal(run["estimated_usd_known_usage"]):
        raise ValueError("cost_total_mismatch")
    measure = ("current_ns", "expanded_ns", "input_tokens", "output_tokens", "thinking_tokens",
               "generation_seconds", "count_and_setup_seconds", "attempt_seconds")
    metrics = {
        "freeze_sha256": digest(FREEZE), "frozen_jst": frozen["frozen_jst"],
        "file_sha256": frozen["file_sha256"], "environment": {key: frozen[key] for key in (
            "model", "api_version", "effort", "thinking", "display", "service_tier", "stream",
            "reservation_usd", "max_output_tokens", "python", "os",
        )},
        "run": run, "by_condition": group_stats, "gates": method_stats, "defect_detection": outside_counts,
        "totals": {key: sum(row[key] for row in scored if row.get(key) is not None) for key in measure},
        "measurement_coverage": {key: sum(row.get(key) is not None for row in scored) for key in measure},
        "median_generation_seconds": median([row["generation_seconds"] for row in scored
                                             if "generation_seconds" in row] or [0]),
        "pair_check_ns": frozen["pair_check_ns"], "checker_confirmation_ns": frozen["checker_confirmation_ns"],
        "maintenance_probe": frozen["maintenance_probe"], "representative_ids": list(translations),
        "trials": scored,
    }
    (HERE / "public-runs.json").write_text(pretty(metrics) + "\n", encoding="utf-8", newline="\n")
    (PRIVATE / "all-trials.md").write_text("\n\n".join(answers) + "\n", encoding="utf-8", newline="\n")
    (PRIVATE / "representative-ja.md").write_text("\n\n".join(reps) + "\n", encoding="utf-8", newline="\n")
    print(pretty({key: value for key, value in metrics.items() if key not in {"trials", "file_sha256"}}))


if __name__ == "__main__":
    analyze()
