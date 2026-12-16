"""Offline audit of saved runs and the pre-registered pilot-to-main gate.

The audit replays every saved response through the same job runner. Each regenerated prompt
(including the actual upstream text handed to children and merges) and every score must match
the saved records exactly.
"""

from decimal import Decimal
import tempfile
from pathlib import Path

from ai_lab import personal_api as api

from . import fixtures, grading, run, transport


class Replay:
    def __init__(self, folder, names):
        self.folder, self.names, self.prompts = folder, list(names), []

    def __call__(self, budget, messages, dispatch, received):
        name = self.names.pop(0)
        saved = run.read(self.folder / f"{name}-response.json")
        self.prompts.append((name, messages))
        budget.reserve(transport.RESERVATION)
        dispatch(0, transport.RESERVATION, transport.payload_for(messages)["max_tokens"])
        received(saved["observation"], 0)
        usage = saved["observation"]["usage"]
        cost = api.token_cost("anthropic", transport.MODEL, usage["input_tokens"], usage["output_tokens"])
        budget.settle(transport.RESERVATION, cost)
        return saved["observation"], cost


def audit(phase, private=run.PRIVATE):
    folder = private / phase
    cases = {case.id: case for case in fixtures.cases(phase)}
    report = {"jobs": 0, "calls": 0, "input_mismatch": 0, "score_mismatch": 0, "cap_not_16384": 0,
              "max_request_seconds": 0.0, "usd": Decimal("0")}
    for case, rep, method in fixtures.schedule(phase):
        job_dir = folder / f"{case.id}-{rep}-{method}"
        if not (job_dir / "job.json").exists():
            continue
        saved = run.read(job_dir / "job.json")
        names = [call["name"] for call in saved["calls"]]
        replay = Replay(job_dir, names)
        budget = api.Budget(api.Limits(50, Decimal("10"), 3600))
        with tempfile.TemporaryDirectory() as temp:
            again = run.Job(Path(temp) / "job", cases[case.id], rep, method, budget, replay,
                            grading.gold(cases[case.id])).run()
        report["jobs"] += 1
        for name, messages in replay.prompts:
            report["calls"] += 1
            dispatch = run.read(job_dir / f"{name}-dispatch.json")
            report["input_mismatch"] += run.read(job_dir / f"{name}-input.json") != messages
            report["input_mismatch"] += dispatch["messages_sha256"] != run.digest(messages)
            report["cap_not_16384"] += dispatch["request_max_tokens"] != transport.CAP
            response = run.read(job_dir / f"{name}-response.json")
            report["max_request_seconds"] = max(report["max_request_seconds"], response["request_seconds"])
        strip = lambda job: {k: v for k, v in job.items() if k not in ("seconds",)}  # noqa: E731
        report["score_mismatch"] += strip(again) != strip(saved)
        report["usd"] += Decimal(saved["usd"])
    report["usd"] = str(report["usd"])
    return report


def gate():
    pilot = run.read(run.PRIVATE / "pilot/phase.json")
    report = audit("pilot")
    planned = len(list(fixtures.schedule("pilot")))
    projected = Decimal(report["usd"]) / planned * len(list(fixtures.schedule("main")))
    checks = {
        "completed_without_stop": pilot["stop"] is None and len(pilot["jobs"]) == planned == report["jobs"],
        "all_caps_16384": report["cap_not_16384"] == 0 and report["calls"] > 0,
        "replay_matches_records": report["input_mismatch"] == 0 and report["score_mismatch"] == 0,
        "no_call_over_100s": report["max_request_seconds"] <= 100,
        "projected_main_within_half_cap": projected <= Decimal(run.CAPS["main"]["usd"]) / 2,
    }
    result = {"decided_jst": run.time_jst(), "pilot_phase_sha256": run.digest(pilot), "audit": report,
              "projected_main_usd": str(projected), "checks": checks, "proceed": all(checks.values())}
    run.write(run.HERE / "promotion.json", result)
    return result


if __name__ == "__main__":
    import json
    import sys
    if sys.argv[1:] == ["gate"]:
        print(json.dumps(gate(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(audit(sys.argv[1]), ensure_ascii=False, indent=2))
