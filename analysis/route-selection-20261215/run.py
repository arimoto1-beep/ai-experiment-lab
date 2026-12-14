"""Pre-register, verify, and execute a route-selection phase."""

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import platform
import time

from ai_lab import personal_api as api
from ai_lab.windows_credentials import CredentialError

from . import scoring, tasks, transport

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results/exp035-b271"
COUNTS = {"pilot": 40, "main": 144}
LIMITS = {"pilot": ("0.15", 6000), "main": ("0.54", 19800)}
TOTAL_LIMIT = Decimal("0.69")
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


def frozen(phase):
    return HERE / f"freeze-{phase}.json"


def bundle(phase):
    plans = list(tasks.schedule(phase))
    keys = {case.id: scoring.reference(case) for case, _, _ in plans}
    count = sum(len(job) for _, _, jobs in plans for job in jobs)
    dollars, seconds = LIMITS[phase]
    if count != COUNTS[phase] or transport.RESERVATION * count > Decimal(dollars):
        raise ValueError("reservation_or_count_mismatch")
    files = [HERE / name for name in ("tasks.py", "scoring.py", "transport.py", "run.py", "test_offline.py",
                                     "preregistration.md", "policy.py")]
    files += [ROOT / "ai_lab" / name for name in ("personal_api.py", "api_summary_probe.py")]
    seeds = []
    for case, rep, jobs in plans:
        expected = keys[case.id]
        entries = {}
        upstream = ()
        for job in jobs:
            for step in job:
                text = tasks.prompt(case, step, upstream)
                if len(canonical([{"role": "user", "content": text}])) > api.MAX_PROMPT_BYTES:
                    raise ValueError("fixture_size_mismatch")
                entries[step] = digest(text)
                if step.startswith("child"):
                    gold = scoring.expected_for(case, step, expected)
                    upstream += ("\n".join(f"{key} {value}" for key, value in gold.items()),)
        seeds.append({"case": case.id, "repeat": rep, "difficulty": case.difficulty, "layout": case.layout,
                      "fixed": tasks.fixed(case), "condition_order": jobs, "fixture_sha256": digest(asdict(case)),
                      "reference_sha256": digest(expected), "prompt_sha256_with_reference_handoffs": entries})
    manifest = {
        "phase": phase, "model": transport.MODEL, "effort": "high", "api_version": api.ANTHROPIC_VERSION,
        "thinking": "adaptive/summarized", "caps": {"dollars": dollars, "seconds": seconds,
        "request_seconds": api.REQUEST_TIMEOUT, "output": transport.CAP, "calls": count,
        "input_reserved": api.RESERVED_INPUT, "input_preflight": api.MAX_INPUT_ESTIMATE},
        "files_sha256": {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                         for p in files},
        "trials": seeds,
    }
    return manifest, plans, keys


def verified(phase):
    manifest, plans, keys = bundle(phase)
    if digest(manifest) != digest(read(frozen(phase))["manifest"]):
        raise ValueError("freeze_mismatch")
    return manifest, plans, keys


def body(obs, kind):
    return "\n".join(block["content"] for block in obs["content"] if block["type"] == kind)


def perform(phase):
    manifest, plans, keys = verified(phase)
    folder = PRIVATE / phase
    dollars, limit_seconds = LIMITS[phase]
    if phase == "main":
        pilot = read(PRIVATE / "pilot/phase.json")
        promotion = read(HERE / "promotion.json")
        if pilot["stop"] or pilot["completed"] != COUNTS["pilot"] or not promotion["proceed"]:
            raise ValueError("pilot_gate")
        if digest(pilot) != promotion["pilot_phase_sha256"]:
            raise ValueError("pilot_gate_record_mismatch")
        if Decimal(pilot["estimated_usd"]) + Decimal(dollars) > TOTAL_LIMIT:
            raise ValueError("total_cost_limit")
    write(folder / "started.json", {"jst": time_jst(), "freeze_sha256": digest(manifest),
                                   "python": platform.python_version(), "os": platform.system()})
    budget = api.Budget(api.Limits(COUNTS[phase], Decimal(dollars), limit_seconds))
    started = time.monotonic()
    completed, stop, trial = 0, None, None
    try:
        for case, rep, jobs in plans:
            for job in jobs:
                upstream = ()
                job_started = time.monotonic()
                for step in job:
                    trial = f"{case.id}-{rep}-{step}"
                    messages = [{"role": "user", "content": tasks.prompt(case, step, upstream)}]
                    write(folder / f"{trial}-input.json", messages)

                    def dispatch(estimate, reserve):
                        write(folder / f"{trial}-dispatch.json", {"sent_jst": time_jst(),
                              "messages_sha256": digest(messages), "count_tokens": estimate, "reserve_usd": str(reserve)})

                    def received(observation, seconds):
                        write(folder / f"{trial}-response.json", {"received_jst": time_jst(),
                              "request_seconds": seconds, "observation": observation})

                    obs, cost = transport.complete(budget, messages, dispatch, received)
                    raw = body(obs, "text")
                    tick = time.perf_counter_ns()
                    if step in ("judge", "plan"):
                        score = scoring.choice(raw, obs["stop_reason"])
                    else:
                        gold = scoring.expected_for(case, step, keys[case.id])
                        score = scoring.evaluate(case, step, raw, obs["stop_reason"], gold)
                    check_ns = time.perf_counter_ns() - tick
                    if step.startswith("child"):
                        # Preserve the real output, including any fence or missing fields.
                        upstream += (raw or "[提出本文なし]",)
                    write(folder / f"{trial}-score.json", {
                        "case": case.id, "repeat": rep, "step": step, "score": score,
                        "cost_usd": str(cost), "validation_ns": check_ns,
                    })
                    completed += 1
                    print(f"{phase} {completed}/{COUNTS[phase]} {trial}", flush=True)
                write(folder / f"{case.id}-{rep}-{job[0]}-job.json",
                      {"seconds": time.monotonic() - job_started, "steps": job})
    except (api.ApiError, CredentialError, OSError, ValueError, TypeError, KeyError) as error:
        stop = str(error) if isinstance(error, (api.ApiError, CredentialError)) else type(error).__name__
    result = {"phase": phase, "ended_jst": time_jst(), "wall_seconds": time.monotonic() - started,
              "completed": completed, "dispatched": len(list(folder.glob("*-dispatch.json"))),
              "reservations": budget.calls, "usage_unsettled": budget.unsettled,
              "estimated_usd": str(budget.estimated), "stop": stop, "stopped_at": trial if stop else None}
    write(folder / "phase.json", result)
    print(json.dumps(result), flush=True)
    return int(bool(stop))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "verify", "run"))
    parser.add_argument("phase", choices=COUNTS)
    args = parser.parse_args()
    if args.action == "freeze":
        write(frozen(args.phase), {"registered_jst": time_jst(), "manifest": bundle(args.phase)[0]})
    elif args.action == "verify":
        verified(args.phase)
    else:
        return perform(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
