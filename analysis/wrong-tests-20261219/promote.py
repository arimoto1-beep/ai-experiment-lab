"""Experiment #40: audit of saved trials and the pre-registered pilot-to-main gate.

    python -E -s -B -m analysis.wrong-tests-20261219.promote audit pilot|main
    python -E -s -B -m analysis.wrong-tests-20261219.promote gate

The audit regrades every saved answer and compares with the saved grade, regenerates every prompt and
compares its hash, and checks the recorded HTTP bodies (model, effort, thinking, max_tokens, stream, tier,
no system prompt, no tools). The gate also compares the machine outcome with the developer's reading of
each pilot answer (pilot-review.json, written before the gate). A failed gate never proceeds to main.
"""

from decimal import Decimal
import json
import sys

from . import grading, run, tasks

transport = run.transport
EXPECTED_BODY = {"model": transport.MODEL, "thinking": {"type": "adaptive", "display": "summarized"},
                 "output_config": {"effort": "high"}, "max_tokens": transport.CAP,
                 "service_tier": "standard_only", "stream": True}


def body_problems(sent, messages):
    """Problems in the recorded bodies of one trial: exactly one count and one generation call."""
    paths = [s["path"] for s in sent]
    if paths != ["/v1/messages/count_tokens", "/v1/messages"]:
        return [f"paths {paths}"]
    out = []
    gen = sent[1]["body"]
    for key, want in EXPECTED_BODY.items():
        if gen.get(key) != want:
            out.append(f"{key}={gen.get(key)!r}")
    extra = set(gen) - set(EXPECTED_BODY) - {"messages"}
    if extra:
        out.append(f"extra keys {sorted(extra)}")
    want_hash = run.redact({"messages": messages})["messages"]
    if gen["messages"] != want_hash or sent[0]["body"]["messages"] != want_hash:
        out.append("message hash")
    return out


def audit(phase, private=run.PRIVATE, regrade=True):
    folder = private / phase
    rep = {"trials": 0, "prompt_mismatch": 0, "grade_mismatch": [], "body_problems": {}, "model_mismatch": 0,
           "stops": {}, "extraction_absent": [], "summaries_with_text": 0, "thinking_positive": 0,
           "max_output_tokens": 0, "max_request_seconds": 0.0, "usd": Decimal("0")}
    for cell in tasks.schedule(phase):
        name = tasks.trial_id(*cell)
        if not (folder / f"{name}-{run.GRADE}.json").exists():
            continue
        messages = run.read(folder / f"{name}-input.json")
        meta = run.read(folder / f"{name}-meta.json")
        saved = run.read(folder / f"{name}-{run.GRADE}.json")
        response = run.read(folder / f"{name}-response.json")
        rep["trials"] += 1
        rep["prompt_mismatch"] += messages != [{"role": "user", "content": tasks.prompt(*cell[:3])}]
        probs = body_problems(run.read(folder / f"{name}-sent.json"), messages)
        if probs:
            rep["body_problems"][name] = probs
        rep["model_mismatch"] += meta["model"] != transport.MODEL
        rep["stops"][meta["stop"]] = rep["stops"].get(meta["stop"], 0) + 1
        if "absent" in (saved["extraction"]["impl"]["method"], saved["extraction"]["tests"]["method"]):
            rep["extraction_absent"].append(name)
        rep["summaries_with_text"] += meta["summary_chars"] > 0
        rep["thinking_positive"] += (meta["thinking_tokens"] or 0) > 0
        rep["max_output_tokens"] = max(rep["max_output_tokens"], meta["output_tokens"])
        rep["max_request_seconds"] = max(rep["max_request_seconds"], response["request_seconds"])
        rep["usd"] += Decimal(meta["usd"])
        if regrade:
            again = grading.grade(cell[0], cell[1], run.body(response["observation"], "text"))
            again["correct_artifact"] = grading.correct_artifact(cell[1], cell[2], again)
            again["summary_aux"] = grading.aux_text(run.body(response["observation"], "thinking"))
            if json.loads(json.dumps(again)) != saved:
                rep["grade_mismatch"].append(name)
    rep["usd"] = str(rep["usd"])
    return rep


def gate():
    pilot = run.read(run.PRIVATE / "pilot/phase.json")
    report = audit("pilot")
    review = run.read(run.HERE / "pilot-review.json")["trials"]
    planned = len(tasks.schedule("pilot"))
    mismatches = []
    for cell in tasks.schedule("pilot"):
        name = tasks.trial_id(*cell)
        path = run.PRIVATE / "pilot" / f"{name}-{run.GRADE}.json"
        if path.exists() and run.read(path)["outcome"] != review.get(name, {}).get("outcome"):
            mismatches.append(name)
    projected = Decimal(report["usd"]) / planned * len(tasks.schedule("main"))
    checks = {
        "completed_without_stop": pilot["stop"] is None and len(pilot["trials"]) == planned == report["trials"],
        "all_end_turn": report["stops"] == {"end_turn": planned},
        "model_ids_match": report["model_mismatch"] == 0,
        "sent_bodies_as_registered": not report["body_problems"],
        "prompts_and_grades_reproduce": report["prompt_mismatch"] == 0 and not report["grade_mismatch"],
        "extraction_failures_at_most_one": len(report["extraction_absent"]) <= 1,
        "machine_outcome_matches_reading": not mismatches,
        "summary_obtained_when_thinking": report["thinking_positive"] == 0 or report["summaries_with_text"] > 0,
        "projected_main_within_cap": projected <= Decimal(run.CAPS["main"]["usd"]),
    }
    result = {"decided_jst": run.time_jst(), "grader_version": grading.VERSION, "pilot_phase_sha256": run.digest(pilot), "audit": report,
              "reading_mismatches": mismatches, "projected_main_usd": str(projected), "checks": checks,
              "proceed": all(checks.values())}
    run.write(run.HERE / "promotion.json", result)
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["gate"]:
        print(json.dumps(gate(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(audit(sys.argv[2]), ensure_ascii=False, indent=2))
