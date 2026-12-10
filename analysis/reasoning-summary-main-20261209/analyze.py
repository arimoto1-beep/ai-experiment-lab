"""Verify captures, join independent ratings, and summarize the fixed comparison."""

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re
from statistics import median

from .review import capture, review
from .run import HERE, ORDER, input_hash, load, messages_by_case, pilot
from .score import DIRECT_INSTRUCTIONS, ITEMS, answer_score


def direct_alignment(case, summary, answer):
    flags = answer["items"]
    matches, mismatches, summary_silent, answer_silent = [], [], [], []
    for item in ITEMS[case]:
        if item in summary["mentions"]:
            if flags[item]:
                matches.append(item)
            elif item in summary["plans"]:
                mismatches.append(item)
            else:
                answer_silent.append(item)
        elif flags[item]:
            summary_silent.append(item)
    return {
        label: values for label, values in (
            ("match", matches), ("mismatch", mismatches),
            ("summary_silent", summary_silent), ("answer_silent", answer_silent),
        ) if values
    }


def collect(root):
    plan = load(root / "plan.json")
    ledger = load(root / "run.json")
    inputs = messages_by_case()
    if plan["order"] != ORDER or plan["input_sha256"] != {k: input_hash(v) for k, v in inputs.items()}:
        raise ValueError("Plan identity mismatch")
    if plan["model"] != pilot.MODEL or plan["display"] != pilot.DISPLAY:
        raise ValueError("Plan conditions mismatch")
    answer_codes = {trial: code for code, trial, _ in review(root, "text")}
    summary_codes = {trial: code for code, trial, _ in review(root, "thinking")}
    answers = load(HERE / "answer-ratings.json")
    summaries = load(HERE / "summary-ratings.json")
    free_alignment = load(HERE / "alignment.json")
    expected_answers = {ref for trial, ref in answer_codes.items() if trial[0] not in ("F", "M")}
    if set(answers) != expected_answers or set(summaries) != set(summary_codes.values()):
        raise ValueError("Independent rating coverage mismatch")
    expected_alignment = {
        ref for trial, ref in summary_codes.items() if trial in answer_codes and trial[0] not in DIRECT_INSTRUCTIONS
    }
    if set(free_alignment) != expected_alignment:
        raise ValueError("Free-form alignment coverage mismatch")
    rows = []
    for trial in ORDER:
        case, display = trial[0], pilot.DISPLAY[trial[-1]]
        attempt_path = root / f"{trial}-attempt.json"
        path = root / f"{trial}-observation.json"
        attempt = load(attempt_path) if attempt_path.exists() else None
        row = {
            "trial": trial, "case": case, "display": display, "attempt": attempt,
            "status": "failed" if ledger["failure"] and ledger["failure"]["trial"] == trial else "not_run",
        }
        rows.append(row)
        if not path.exists():
            continue
        record = load(path)
        if not attempt or attempt["input_sha256"] != plan["input_sha256"][case] or (
            record["trial"], record["display"], record["model"]
        ) != (trial, display, pilot.MODEL):
            raise ValueError(f"Observation identity mismatch: {trial}")
        final = capture.text_for(record, "text")
        body = capture.text_for(record, "thinking")
        usage = record["usage"]
        cost = pilot.token_cost("anthropic", pilot.MODEL, usage["input_tokens"], usage["output_tokens"])
        if cost != Decimal(record["estimated_usd"]):
            raise ValueError(f"Cost mismatch: {trial}")
        answer_code, summary_code = answer_codes.get(trial), summary_codes.get(trial)
        answer = answer_score(case, final, answers.get(answer_code, {})) if answer_code else None
        summary = summaries.get(summary_code)
        if summary and (
            summary["case"] != case or not set(summary["mentions"]) <= set(ITEMS[case])
            or not set(summary["plans"]) <= set(summary["mentions"])
        ):
            raise ValueError(f"Invalid summary rating: {trial}")
        alignment = None
        if summary:
            summary = {
                "language": "English", "style": "first_person", **summary,
                "contains_japanese_examples": bool(re.search(r"[ぁ-ゖァ-ヺ一-龯]", body)),
            }
        if summary and answer:
            alignment = (
                direct_alignment(case, summary, answer) if case in DIRECT_INSTRUCTIONS
                else free_alignment[summary_code]
            )
        row.update({
            "status": "valid" if answer else "invalid", "api_model": record["model"],
            "stop_reason": record["stop_reason"], "completed_jst": record["completed_jst"],
            "wall_seconds": record["wall_seconds"], "timeline": capture.timeline(record),
            "observation_sha256": pilot.sha256(path.read_bytes()), "message_sha256": record["message_sha256"],
            "summary_body_sha256": pilot.sha256(body.encode()) if summary else None,
            "summary_state": "text" if summary else "empty" if record["thinking_blocks"] else "no_block",
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "estimated_usd": str(cost), "final_answer": final,
            "answer_code": answer_code, "answer_rating": answer, "summary_code": summary_code,
            "summary_rating": summary, "alignment": alignment,
        })
    observed = [row for row in rows if "timeline" in row]
    if ledger["completed"] != [row["trial"] for row in observed] or len({
        row["message_sha256"] for row in observed
    }) != len(observed):
        raise ValueError("Capture ledger mismatch")
    if not ledger["unsettled"] and sum(Decimal(r["estimated_usd"]) for r in observed) != Decimal(
        ledger["estimated_usd_known_usage"]
    ):
        raise ValueError("Ledger cost mismatch")
    return {"plan": plan, "run": ledger, "trials": rows}


def paired(rows):
    indexed = {row["trial"]: row for row in rows if row["status"] == "valid"}
    result = []
    for pair in dict.fromkeys(trial[:2] for trial in ORDER):
        omitted, summarized = (indexed.get(f"{pair}-{suffix}") for suffix in ("O", "S"))
        if omitted is None or summarized is None:
            continue
        first_o = omitted["timeline"]["text"]["first"]["elapsed_ms"]
        first_s = summarized["timeline"]["text"]["first"]["elapsed_ms"]
        thinking_o, thinking_s = omitted["thinking_tokens"], summarized["thinking_tokens"]
        result.append({
            "pair": pair, "same_answer_text": omitted["final_answer"] == summarized["final_answer"],
            "first_answer_delta_ms": round(first_s - first_o, 3),
            "wall_delta_ms": round((summarized["wall_seconds"] - omitted["wall_seconds"]) * 1000),
            "thinking_delta": thinking_s - thinking_o if None not in (thinking_o, thinking_s) else None,
            "cost_delta_usd": str(Decimal(summarized["estimated_usd"]) - Decimal(omitted["estimated_usd"])),
        })
    return result


def conditions(rows):
    result = {}
    for display in pilot.DISPLAY.values():
        group = [row for row in rows if row["display"] == display]
        valid = [row for row in group if row["status"] == "valid"]
        thinking = [row["thinking_tokens"] for row in valid if row["thinking_tokens"] is not None]
        graded = [row for row in valid if row["case"] != "C"]
        result[display] = {
            "planned": len(group), "valid": len(valid), "graded": len(graded),
            "correct": sum(row["answer_rating"]["correct"] for row in graded),
            "requested_form": sum(row["answer_rating"]["requested_form"] for row in valid),
            "conflict_approach": dict(Counter(
                row["answer_rating"]["stance"] for row in valid if row["case"] == "C"
            )),
            "summary_state": dict(Counter(row["summary_state"] for row in valid)),
            "input_tokens": sum(row["input_tokens"] for row in valid),
            "output_tokens": sum(row["output_tokens"] for row in valid),
            "thinking_known": len(thinking), "thinking_tokens": sum(thinking),
            "first_answer_median_ms": round(median(
                row["timeline"]["text"]["first"]["elapsed_ms"] for row in valid
            ), 3) if valid else None,
            "wall_median_seconds": round(median(row["wall_seconds"] for row in valid), 4) if valid else None,
            "estimated_usd": str(sum(Decimal(row["estimated_usd"]) for row in valid)),
        }
    return result


def pair_deltas(pairs):
    result = {}
    for field in ("first_answer_delta_ms", "wall_delta_ms", "thinking_delta", "cost_delta_usd"):
        values = [row[field] for row in pairs if row[field] is not None]
        currency = field == "cost_delta_usd"
        if currency:
            values = [Decimal(value) for value in values]
        middle = median(values) if values else None
        result[field] = {
            "pairs": len(values), "higher": sum(value > 0 for value in values),
            "lower": sum(value < 0 for value in values), "equal": sum(value == 0 for value in values),
            "median": str(middle) if currency and middle is not None else middle,
        }
    return result


def summarize(data):
    rows = data["trials"]
    pairs = paired(rows)
    summaries = [row for row in rows if row.get("summary_rating")]
    alignments = [row["alignment"] for row in summaries if row["alignment"] is not None]
    variation = {}
    compliance = {}
    for case, names in ITEMS.items():
        group = [row for row in summaries if row["case"] == case]
        variation[case] = {
            "summaries_observed": len(group),
            "distinct_summary_texts": len({row["summary_body_sha256"] for row in group}),
            "distinct_item_patterns": len({
                tuple(sorted(row["summary_rating"]["mentions"])) for row in group
            }),
            "item_mentions": {name: sum(name in row["summary_rating"]["mentions"] for row in group) for name in names},
            "stances": dict(Counter(row["summary_rating"]["stance"] for row in group)),
        }
        if case in DIRECT_INSTRUCTIONS:
            items = {name: Counter() for name in names}
            for row in rows:
                if row["display"] != "summarized" or row["case"] != case or row["status"] != "valid":
                    continue
                summary = row["summary_rating"]
                for name in names:
                    mention = "no_summary" if summary is None else (
                        "mentioned" if name in summary["mentions"] else "silent"
                    )
                    obeyed = "pass" if row["answer_rating"]["items"][name] else "fail"
                    items[name][f"{mention}_{obeyed}"] += 1
            compliance[case] = items
    return {
        "status_counts": dict(Counter(row["status"] for row in rows)),
        "conditions": conditions(rows),
        "by_case": {case: conditions([row for row in rows if row["case"] == case]) for case in ITEMS},
        "pairs": pairs, "pair_deltas": pair_deltas(pairs),
        "alignment": {
            "denominator": len(alignments),
            "trials": dict(Counter(label for row in alignments for label, values in row.items() if values)),
            "items": dict(Counter(label for row in alignments for label in row for _ in row[label])),
        },
        "summary_delivery": {
            "summary_fragments": sum(row["timeline"]["thinking"]["fragments"] for row in summaries),
            "orders": dict(Counter(row["timeline"]["order"] for row in summaries)),
            "language": dict(Counter(row["summary_rating"]["language"] for row in summaries)),
            "style": dict(Counter(row["summary_rating"]["style"] for row in summaries)),
        },
        "variation": variation, "instruction_compliance": compliance,
        "pilot_only_main": conditions([row for row in rows if row["case"] in ("F", "A", "P")]),
        "pilot_original": conditions(load(pilot.HERE / "public-runs.json")["trials"]),
    }


def write(path, data):
    with path.open("w", encoding="utf-8", newline="\n") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("private_results", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    data = collect(args.private_results)
    write(args.output_dir / "public-runs.json", data)
    write(args.output_dir / "summary.json", summarize(data))


if __name__ == "__main__":
    main()
