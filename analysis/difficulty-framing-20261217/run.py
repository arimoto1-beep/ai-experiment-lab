"""Freeze, verify and execute B311 phases. Each trial is one fresh single-message Messages API call.

The request path is the #36 transport, reused unchanged (16,384-token cap incl. thinking, adaptive thinking
with summarized display, effort high, SSE, standard tier, no tools, no cache, no automatic retry).
"""

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import importlib
import json
from pathlib import Path
import platform
import time

from ai_lab import personal_api as api
from ai_lab.windows_credentials import CredentialError

from . import grading, problems

transport = importlib.import_module("analysis.decomposition-depth-20261216.transport")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results/exp037-b311"
CAPS = {"pilot": {"usd": "0.10", "seconds": 1800, "calls": 6},
        "main": {"usd": "0.60", "seconds": 5400, "calls": 48}}
TOTAL_USD = Decimal("1.00")
JST = timezone(timedelta(hours=9))


def time_jst():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(data):
    return sha256(canonical(data)).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def body(obs, kind):
    return "\n".join(block["content"] for block in obs["content"] if block["type"] == kind)


def frozen(phase):
    return HERE / f"freeze-{phase}.json"


def bundle(phase):
    files = [HERE / name for name in ("problems.py", "grading.py", "run.py", "promote.py", "test_offline.py",
                                     "preregistration.md")]
    files += [ROOT / "analysis/decomposition-depth-20261216/transport.py"]
    files += [ROOT / "ai_lab" / name for name in ("personal_api.py", "api_summary_probe.py")]
    caps = CAPS[phase]
    if Decimal(caps["usd"]) < transport.RESERVATION * caps["calls"]:
        raise ValueError("cap_below_worst_case")
    return {
        "phase": phase, "model": transport.MODEL, "effort": "high", "api_version": api.ANTHROPIC_VERSION,
        "thinking": "adaptive/summarized", "output_cap": transport.CAP, "caps": caps, "total_usd": str(TOTAL_USD),
        "worst_case_usd": str(transport.RESERVATION * caps["calls"]),
        "request_seconds": api.REQUEST_TIMEOUT, "input_reserved": api.RESERVED_INPUT,
        "files_sha256": {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                         for p in files},
        "intros": problems.INTROS, "instruction": problems.INSTRUCTION,
        "problems": {p.id: {"level": p.level, "question": p.question, "answer_sha256": digest(problems.gold(p))}
                     for p in problems.PROBLEMS[phase]},
        "prompts_sha256": {problems.trial_id(p, rep, c): digest(problems.prompt(p, c))
                           for p, rep, c in problems.schedule(phase)},
        "order": [problems.trial_id(p, rep, c) for p, rep, c in problems.schedule(phase)],
    }


def verified(phase):
    manifest = bundle(phase)
    if digest(manifest) != digest(read(frozen(phase))["manifest"]):
        raise ValueError("freeze_mismatch")
    return manifest


def trial(folder, problem, rep, condition, budget, complete):
    """One independent call. The model receives only the prompt; the answer stays in this process."""
    name = problems.trial_id(problem, rep, condition)
    messages = [{"role": "user", "content": problems.prompt(problem, condition)}]
    write(folder / f"{name}-input.json", messages)

    def dispatch(estimate, reserve, sent_cap):
        write(folder / f"{name}-dispatch.json", {
            "sent_jst": time_jst(), "messages_sha256": digest(messages), "count_tokens": estimate,
            "reserve_usd": str(reserve), "request_max_tokens": sent_cap})

    def received(observation, seconds):
        write(folder / f"{name}-response.json", {"received_jst": time_jst(), "request_seconds": seconds,
                                                 "observation": observation})

    obs, cost = complete(budget, messages, dispatch, received)
    record = score_record(problem, rep, condition, obs, cost)
    write(folder / f"{name}-score.json", record)
    return record


def score_record(problem, rep, condition, obs, cost):
    usage = obs["usage"]
    thinking = (usage.get("output_tokens_details") or {}).get("thinking_tokens")
    return {"trial": problems.trial_id(problem, rep, condition), "problem": problem.id, "level": problem.level,
            "repeat": rep, "condition": condition, "stop": obs["stop_reason"], "usd": str(cost),
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "thinking_tokens": thinking,
            "score": grading.grade(body(obs, "text"), obs["stop_reason"], problems.gold(problem)),
            "summary": grading.summary_flags(body(obs, "thinking"))}


def perform(phase, complete=transport.complete, private=PRIVATE):
    manifest = verified(phase)
    folder = private / phase
    caps = CAPS[phase]
    if phase == "main":
        pilot = read(private / "pilot/phase.json")
        promotion = read(HERE / "promotion.json")
        if pilot["stop"] or not promotion["proceed"] or digest(pilot) != promotion["pilot_phase_sha256"]:
            raise ValueError("pilot_gate")
        if Decimal(pilot["estimated_usd"]) + Decimal(caps["usd"]) > TOTAL_USD:
            raise ValueError("total_cost_limit")
    write(folder / "started.json", {"jst": time_jst(), "freeze_sha256": digest(manifest),
                                   "python": platform.python_version(), "os": platform.system()})
    budget = api.Budget(api.Limits(caps["calls"], Decimal(caps["usd"]), caps["seconds"]))
    started = time.monotonic()
    done, stop, current = [], None, None
    try:
        for problem, rep, condition in problems.schedule(phase):
            current = problems.trial_id(problem, rep, condition)
            record = trial(folder, problem, rep, condition, budget, complete)
            done.append(current)
            print(f"{phase} {len(done)} {current} stop={record['stop']} correct={record['score']['correct']} "
                  f"value={record['score']['value']} thinking={record['thinking_tokens']} "
                  f"out={record['output_tokens']} usd={record['usd']}", flush=True)
    except (api.ApiError, CredentialError, OSError, ValueError, TypeError, KeyError,
            transport.JobInputLimit) as error:
        stop = str(error) if isinstance(error, (api.ApiError, CredentialError)) else type(error).__name__
    result = {"phase": phase, "ended_jst": time_jst(), "wall_seconds": time.monotonic() - started,
              "trials": done, "dispatched": len(list(folder.glob("*-dispatch.json"))),
              "reservations": budget.calls, "usage_unsettled": budget.unsettled,
              "estimated_usd": str(budget.estimated), "stop": stop, "stopped_at": current if stop else None}
    write(folder / "phase.json", result)
    print(json.dumps(result), flush=True)
    return int(bool(stop))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "verify", "run"))
    parser.add_argument("phase", choices=CAPS)
    args = parser.parse_args()
    if args.action == "freeze":
        write(frozen(args.phase), {"registered_jst": time_jst(), "manifest": bundle(args.phase)})
    elif args.action == "verify":
        verified(args.phase)
    else:
        return perform(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
