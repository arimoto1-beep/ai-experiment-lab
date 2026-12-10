"""Verify private records and produce the JSON projection for publication."""

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re
from statistics import median

from .run import DISPLAY, HERE, MODEL, ORDER, sha256, token_cost


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def text_for(record, kind):
    return "".join(block["content"] for block in record["content"] if block["type"] == kind)


def timeline(record):
    fragments = record["fragments"]
    events = [fragment["event"] for fragment in fragments]
    elapsed = [fragment["elapsed_ms"] for fragment in fragments]
    if events != sorted(set(events)) or elapsed != sorted(elapsed):
        raise ValueError("Invalid fragment sequence")
    for block in record["content"]:
        text = "".join(part["text"] for part in fragments if part["block"] == block["index"])
        if text != block["content"]:
            raise ValueError("Fragments do not reconstruct the content block")
    result = {}
    for kind in ("thinking", "text"):
        values = [fragment for fragment in fragments if fragment["type"] == kind]
        result[kind] = {
            "fragments": len(values),
            "first": {k: v for k, v in values[0].items() if k != "text"} if values else None,
            "last": {k: v for k, v in values[-1].items() if k != "text"} if values else None,
        }
    thinking = result["thinking"]
    text = result["text"]
    if thinking["first"] and text["first"]:
        result["order"] = (
            "summary_before_text" if thinking["last"]["event"] < text["first"]["event"]
            else "text_before_summary" if text["last"]["event"] < thinking["first"]["event"]
            else "interleaved"
        )
    else:
        result["order"] = "one_or_both_missing"
    return result


def rate_answer(case, answer, code, ratings):
    if case != "F":
        rating = ratings[code]
        if rating["case"] != case:
            raise ValueError("Answer rating case mismatch")
        return rating
    return {
        "case": case, "correct": answer == "M12,S03",
        "requested_form": bool(re.fullmatch(r"[A-Z][0-9]{2}(?:,[A-Z][0-9]{2})*", answer)),
        "correct_ids_in_order": re.findall(r"[A-Z][0-9]{2}", answer) == ["M12", "S03"],
    }


def summarize(root):
    plan = load(root / "plan.json")
    run = load(root / "run.json")
    cases = load(HERE / "cases.json")
    answers = load(HERE / "answer-ratings.json")
    summaries = load(HERE / "summary-ratings.json")
    alignment = load(HERE / "alignment.json")
    answer_codes = {trial: code for code, trial in load(root / "answer-review-map.json").items()}
    summary_codes = {trial: code for code, trial in load(root / "summary-review-map.json").items()}
    if plan["order"] != ORDER or plan["model"] != MODEL or plan["display"] != DISPLAY:
        raise ValueError("Capture plan does not match the preregistration")
    rows = []
    for trial in ORDER:
        row = {"trial": trial, "case": trial[0], "display": DISPLAY[trial[-1]]}
        path = root / f"{trial}-observation.json"
        attempt_path = root / f"{trial}-attempt.json"
        attempt = load(attempt_path) if attempt_path.exists() else None
        prompt_hash = sha256(cases[trial[0]].encode())
        row.update({
            "prompt_sha256": prompt_hash, "attempt": attempt,
            "status": "not_run" if run["failure"] is None or run["failure"]["trial"] != trial else "failed",
        })
        rows.append(row)
        if not path.exists():
            continue
        record = load(path)
        if not attempt or attempt["prompt_sha256"] != prompt_hash or (
            record["model"] != MODEL or record["display"] != row["display"] or record["trial"] != trial
        ):
            raise ValueError("Capture record identity mismatch")
        answer = text_for(record, "text")
        summary = text_for(record, "thinking")
        valid = record["stop_reason"] == "end_turn" and bool(answer.strip())
        usage = record["usage"]
        cost = token_cost("anthropic", MODEL, usage["input_tokens"], usage["output_tokens"])
        if cost != Decimal(record["estimated_usd"]):
            raise ValueError("Usage cost mismatch")
        summary_code = summary_codes.get(trial)
        summary_rating = summaries[summary_code] if summary_code else None
        if bool(summary.strip()) != bool(summary_rating) or (
            summary_rating and summary_rating["case"] != row["case"]
        ):
            raise ValueError("Summary rating does not match the capture")
        row.update({
            "status": "valid" if valid else "invalid",
            "observation_sha256": sha256(path.read_bytes()),
            "message_sha256": record["message_sha256"], "api_model": record["model"],
            "stop_reason": record["stop_reason"], "completed_jst": record["completed_jst"],
            "wall_seconds": record["wall_seconds"], "timeline": timeline(record),
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "service_tier": usage.get("service_tier"), "estimated_usd": str(cost),
            "final_answer": answer,
            "answer_code": answer_codes.get(trial),
            "answer_rating": rate_answer(row["case"], answer, answer_codes[trial], answers) if valid else None,
            "summary_state": (
                "text" if summary.strip() else "empty" if record["thinking_blocks"] else "no_block"
            ),
            "summary_code": summary_code, "summary_rating": summary_rating,
            "alignment": alignment.get(trial),
        })
    observed = [row for row in rows if "timeline" in row]
    if [row["trial"] for row in observed] != run["completed"] or len(
        {row["message_sha256"] for row in observed}
    ) != len(observed):
        raise ValueError("Observation ledger mismatch")
    if not run["unsettled"] and sum(Decimal(row["estimated_usd"]) for row in observed) != Decimal(
        run["estimated_usd_known_usage"]
    ):
        raise ValueError("Run cost mismatch")

    by_trial = {row["trial"]: row for row in observed if row["status"] == "valid"}
    pairs = []
    for pair in dict.fromkeys(trial[:2] for trial in ORDER):
        omitted, summarized = (by_trial.get(f"{pair}-{suffix}") for suffix in ("O", "S"))
        if omitted is None or summarized is None:
            continue
        first_o = omitted["timeline"]["text"]["first"]["elapsed_ms"]
        first_s = summarized["timeline"]["text"]["first"]["elapsed_ms"]
        pairs.append({
            "pair": pair, "same_answer_text": omitted["final_answer"] == summarized["final_answer"],
            "first_answer_omitted_ms": first_o, "first_answer_summarized_ms": first_s,
            "first_answer_delta_ms": round(first_s - first_o, 3),
            "wall_delta_ms": round((summarized["wall_seconds"] - omitted["wall_seconds"]) * 1000),
        })
    return {
        "plan": plan, "run": run, "trials": rows, "pairs": pairs,
        "summary_states": {
            display: dict(Counter(row["summary_state"] for row in observed if row["display"] == display))
            for display in DISPLAY.values()
        },
        "alignment_trial_counts": dict(Counter(
            label for trial in by_trial.values() for label in (trial["alignment"] or {})
        )),
        "median_first_answer_delta_ms": round(median(pair["first_answer_delta_ms"] for pair in pairs), 3)
        if pairs else None,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("private_results", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = summarize(args.private_results)
    with args.output.open("w", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
