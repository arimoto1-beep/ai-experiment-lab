"""Offline audit of saved trials and the pre-registered pilot-to-main gate.

Every saved response is replayed through the same trial function; the regenerated prompt, its hash,
the sent max_tokens and the score must match the saved records. The gate also compares the machine
headline with the developer's reading of each pilot answer (pilot-review.json, written before the gate).
"""

from decimal import Decimal
import json
from pathlib import Path
import sys
import tempfile

from ai_lab import personal_api as api

from . import problems, run

transport = run.transport


def audit(phase, private=run.PRIVATE):
    folder = private / phase
    report = {"trials": 0, "input_mismatch": 0, "score_mismatch": 0, "cap_not_16384": 0, "max_tokens_stops": 0,
              "max_output_tokens": 0, "max_request_seconds": 0.0, "summaries_with_text": 0,
              "thinking_positive": 0, "extracted": 0, "usd": Decimal("0")}
    for pair, rep, condition, order in problems.schedule(phase):
        name = problems.trial_id(pair, rep, condition, order)
        if not (folder / f"{name}-score.json").exists():
            continue
        saved = run.read(folder / f"{name}-score.json")
        response = run.read(folder / f"{name}-response.json")
        dispatch = run.read(folder / f"{name}-dispatch.json")
        sent = []

        def replay(budget, messages, dispatch_cb, received_cb):
            sent.append(messages)
            budget.reserve(transport.RESERVATION)
            dispatch_cb(0, transport.RESERVATION, transport.payload_for(messages)["max_tokens"])
            received_cb(response["observation"], 0)
            usage = response["observation"]["usage"]
            cost = api.token_cost("anthropic", transport.MODEL, usage["input_tokens"], usage["output_tokens"])
            budget.settle(transport.RESERVATION, cost)
            return response["observation"], cost

        budget = api.Budget(api.Limits(5, Decimal("1"), 600))
        with tempfile.TemporaryDirectory() as temp:
            again = run.trial(Path(temp), pair, rep, condition, order, budget, replay)
        report["trials"] += 1
        report["input_mismatch"] += run.read(folder / f"{name}-input.json") != sent[0]
        report["input_mismatch"] += dispatch["messages_sha256"] != run.digest(sent[0])
        report["cap_not_16384"] += dispatch["request_max_tokens"] != transport.CAP
        report["score_mismatch"] += again != saved
        report["max_tokens_stops"] += saved["stop"] == "max_tokens"
        report["max_output_tokens"] = max(report["max_output_tokens"], saved["output_tokens"])
        report["max_request_seconds"] = max(report["max_request_seconds"], response["request_seconds"])
        report["summaries_with_text"] += saved["summary"]["summary_has_text"]
        report["thinking_positive"] += (saved["thinking_tokens"] or 0) > 0
        report["extracted"] += saved["score"]["extracted"]
        report["usd"] += Decimal(saved["usd"])
    report["usd"] = str(report["usd"])
    return report


def reading_mismatches(phase, review, private=run.PRIVATE):
    """Trials where the machine headline (answer, tag) differs from the developer's reading."""
    out = []
    for pair, rep, condition, order in problems.schedule(phase):
        name = problems.trial_id(pair, rep, condition, order)
        path = private / phase / f"{name}-score.json"
        if not path.exists():
            continue
        score = run.read(path)["score"]
        mine = review[name]
        if [score["headline"], score["headline_tag"]] != [mine["headline"], mine["headline_tag"]]:
            out.append(name)
    return out


def gate():
    pilot = run.read(run.PRIVATE / "pilot/phase.json")
    report = audit("pilot")
    review = run.read(run.HERE / "pilot-review.json")["trials"]
    mismatches = reading_mismatches("pilot", review)
    planned = len(problems.schedule("pilot"))
    main_calls = len(problems.schedule("main"))
    projected = Decimal(report["usd"]) / planned * main_calls
    checks = {
        "completed_without_stop": pilot["stop"] is None and len(pilot["trials"]) == planned == report["trials"],
        "all_caps_16384": report["cap_not_16384"] == 0 and report["trials"] > 0,
        "replay_matches_records": report["input_mismatch"] == 0 and report["score_mismatch"] == 0,
        "no_max_tokens_stop": report["max_tokens_stops"] == 0,
        "headline_extracted_all_but_one": report["extracted"] >= planned - 1,
        "machine_headline_matches_review": not mismatches,
        "summary_obtained_when_thinking": report["thinking_positive"] == 0 or report["summaries_with_text"] > 0,
        "no_call_over_100s": report["max_request_seconds"] <= 100,
        "projected_main_within_half_cap": projected <= Decimal(run.CAPS["main"]["usd"]) / 2,
    }
    result = {"decided_jst": run.time_jst(), "pilot_phase_sha256": run.digest(pilot), "audit": report,
              "reading_mismatches": mismatches, "projected_main_usd": str(projected), "checks": checks,
              "proceed": all(checks.values())}
    run.write(run.HERE / "promotion.json", result)
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["gate"]:
        print(json.dumps(gate(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(audit(sys.argv[1]), ensure_ascii=False, indent=2))
