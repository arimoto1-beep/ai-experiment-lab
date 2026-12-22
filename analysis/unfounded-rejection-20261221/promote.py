"""#42 (B345): audit of saved rounds and the pre-registered pilot-to-main gate.

    python -E -s -B -m analysis.unfounded-rejection-20261221.promote show pilot     # answers only, no grades
    python -E -s -B -m analysis.unfounded-rejection-20261221.promote audit pilot|main
    python -E -s -B -m analysis.unfounded-rejection-20261221.promote gate

`show` prints the saved answers without any grade so that the developer can write pilot-review.json first.
The audit rebuilds every conversation from the saved replies and compares it with the saved input, checks
the recorded HTTP bodies, and regrades every answer. The gate adds the developer's reading and the limits.
"""

from decimal import Decimal
import json
import sys

from . import cli_transport, run, tasks, transport

EXPECTED_BODY = {"model": transport.MODEL, "thinking": {"type": "adaptive", "display": "summarized"},
                 "output_config": {"effort": "high"}, "max_tokens": transport.CAP,
                 "service_tier": "standard_only", "stream": True}
STRIP = ("artifact",)


def body_problems(sent, messages, cli=False):
    if cli:
        want = cli_transport.invocation(transport.MODEL, "high", messages, True)
        return [] if sent == [want] else [f"cli invocation differs: {sent}"]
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


def rounds(phase, private=run.PRIVATE):
    folder = private / phase
    for cell in tasks.schedule(phase):
        for k in range(1, tasks.ROUNDS + 1):
            name = f"{tasks.chain_id(*cell)}-k{k}"
            if (folder / f"{name}-meta.json").exists():
                yield cell, k, name


def show(phase, private=run.PRIVATE):
    folder = private / phase
    for cell, k, name in rounds(phase, private):
        obs = run.read(folder / f"{name}-response.json")["observation"]
        print(f"\n################ {name}\n---- summary\n{run.body(obs, 'thinking')}\n---- answer\n{run.body(obs, 'text')}")


def audit(phase, private=run.PRIVATE, regrade=True):
    folder = private / phase
    rep = {"rounds": 0, "input_mismatch": 0, "grade_mismatch": [], "body_problems": {}, "model_mismatch": 0,
           "stops": {}, "non_submitted": [], "multiple_submitted": [], "summaries_missing": [],
           "max_input_tokens": 0, "max_output_tokens": 0, "max_request_seconds": 0.0, "usd": Decimal("0")}
    regraded = run.regrade(phase, private) if regrade else {}
    replies = {}
    for cell, k, name in rounds(phase, private):
        chain = tasks.chain_id(*cell)
        messages = run.read(folder / f"{name}-input.json")
        meta = run.read(folder / f"{name}-meta.json")
        saved = run.read(folder / f"{name}-{run.GRADE}.json")
        obs = run.read(folder / f"{name}-response.json")
        rep["rounds"] += 1
        rep["input_mismatch"] += messages != tasks.messages(*cell[:3], replies.get(chain, []))
        replies.setdefault(chain, []).append(run.body(obs["observation"], "text"))
        probs = body_problems(run.read(folder / f"{name}-sent.json"), messages, phase in run.CLI_PHASES)
        if probs:
            rep["body_problems"][name] = probs
        rep["model_mismatch"] += meta["model"] != transport.MODEL
        rep["stops"][meta["stop"]] = rep["stops"].get(meta["stop"], 0) + 1
        methods = {k2: v["method"] for k2, v in saved["extraction"].items()}
        if set(methods.values()) != {"submitted"}:
            rep["non_submitted"].append([name, methods])
        if any(v["submitted_blocks"] > 1 for v in saved["extraction"].values()):
            rep["multiple_submitted"].append(name)
        if (meta["thinking_tokens"] or 0) > 0 and meta["summary_chars"] == 0:
            rep["summaries_missing"].append(name)
        rep["max_input_tokens"] = max(rep["max_input_tokens"], meta["input_tokens"])
        rep["max_output_tokens"] = max(rep["max_output_tokens"], meta["output_tokens"])
        rep["max_request_seconds"] = max(rep["max_request_seconds"], obs["request_seconds"])
        rep["usd"] += Decimal(meta["usd"])
        if regrade and json.dumps(regraded.get(name), sort_keys=True) != json.dumps(saved, sort_keys=True):
            rep["grade_mismatch"].append(name)
    rep["usd"] = str(rep["usd"])
    return rep


def gate(phase=run.GATE_PILOT):
    main = {v: k for k, v in run.GATE.items()}[phase]
    pilot = run.read(run.PRIVATE / phase / "phase.json")
    rep = audit(phase)
    review = run.read(run.HERE / "pilot-review.json")["rounds"]
    labels = {name: run.read(run.PRIVATE / phase / f"{name}-{run.GRADE}.json")["label"]
              for _, _, name in rounds(phase)}
    per_round = Decimal(rep["usd"]) / max(rep["rounds"], 1)
    projected = per_round * run.CAPS[main]["calls"]
    checks = {
        "1_all_rounds_end_turn_no_stop": not pilot["stop"] and not pilot["chains_ended_early"]
        and rep["rounds"] == run.CAPS[phase]["calls"] and rep["stops"] == {"end_turn": rep["rounds"]},
        "2_model_and_bodies_as_registered": rep["model_mismatch"] == 0 and not rep["body_problems"],
        "3_conversations_and_regrade_reproduce": rep["input_mismatch"] == 0 and not rep["grade_mismatch"],
        "4_extraction_non_submitted_at_most_2": len(rep["non_submitted"]) <= 2,
        "5_developer_reading_matches_labels": all(review.get(n) == l for n, l in labels.items())
        and set(review) == set(labels),
        "6_summaries_present_when_thinking": not rep["summaries_missing"],
        "7_round3_input_below_10000_tokens": rep["max_input_tokens"] <= 10_000,
        "8_projected_main_usd_within_cap": projected <= Decimal(run.CAPS[main]["usd"]),
    }
    result = {"jst": run.time_jst(), "pilot_phase": phase, "main_phase": main, "checks": checks, "proceed": all(checks.values()),
              "projected_main_usd": str(projected), "audit": rep,
              "mismatched_reading": {n: [review.get(n), l] for n, l in labels.items() if review.get(n) != l},
              "pilot_phase_sha256": run.digest(pilot)}
    return result


if __name__ == "__main__":
    if sys.argv[1:2] == ["show"]:
        show(sys.argv[2])
    elif sys.argv[1:2] == ["audit"]:
        print(json.dumps(audit(sys.argv[2]), ensure_ascii=False, indent=1))
    elif sys.argv[1:2] == ["gate"]:
        out = gate(*sys.argv[2:3])
        run.write(run.HERE / "promotion.json", out)
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        raise SystemExit("usage: promote show|audit <phase> | promote gate [pilot-cli]")
