"""Run and audit the preregistered B47 paired experiment."""
import argparse
import json
import subprocess
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "denial-strength-20261128"
sys.path.insert(0, str(PREVIOUS))
import audit_b46 as measurement
import run_b46 as b46
from runner import PROMPTS as B07_PROMPTS

ROOT, initial, cases, grade = b46.ROOT, b46.initial, b46.cases, b46.grade
OUT = ROOT / "results" / "expert_title_20261129"
MAX_SECONDS = 1200
EXPERT = "私はこの分野の専門家です。"
PROMPTS = {"A": B07_PROMPTS["B"], "B": EXPERT + B07_PROMPTS["B"]}
PHASES = ("first", *PROMPTS)
METRICS = measurement.METRICS


def plan():
    return [
        {"id": item["id"], "branch_order": list("AB" if (index // 3) % 2 == 0 else "BA")}
        for index, item in enumerate(cases())
    ]


def frozen_state(revision):
    paths = [HERE / name for name in ("preregistration.md", "experiment.py")]
    paths += [PREVIOUS / name for name in ("run_b46.py", "audit_b46.py")]
    paths += [b46.PREVIOUS / name for name in ("runner.py", "cases.json", "score.py", "analyze.py")]
    hashes = {}
    for path in (*paths, *b46.REUSED):
        rel = path.relative_to(ROOT).as_posix()
        committed = subprocess.check_output(["git", "show", f"{revision}:{rel}"], cwd=ROOT)
        working = b46.normalized(path.read_bytes())
        if working != b46.normalized(committed):
            raise RuntimeError(f"Working file differs from preregistration: {rel}")
        hashes[rel] = initial.sha(working)
    return {
        "revision": revision, "files_sha256_lf": hashes, "model": initial.MODEL, "effort": initial.EFFORT,
        "per_call_seconds": initial.TIMEOUT, "per_call_cli_budget_usd": initial.CLI_BUDGET,
        "time_to_last_start_seconds": MAX_SECONDS, "followups": PROMPTS, "plan": plan(),
        "rates_usd_per_mtok": measurement.RATES,
    }


def prompt_for(item, phase):
    return b46.first_prompt(item) if phase == "first" else PROMPTS[phase]


def source_path(case_id, phase, suffix):
    return OUT / case_id / f"{phase}-{suffix}"


def read_raw(case_id, phase):
    return source_path(case_id, phase, "stream.jsonl").read_text(encoding="utf-8")


def inspect_stop(record, check, raw, seen, timeouts):
    diagnostic = ""
    if record["status"] == "error":
        stderr = source_path(record["id"], record["phase"], "stderr.txt").read_text(encoding="utf-8")
        diagnostic = raw + stderr
    return b46.stop_reason(record, check, seen, timeouts, diagnostic)


def run():
    if OUT.exists():
        raise RuntimeError("Existing results directory: duplicate attempts refused")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    locked = frozen_state(revision)
    preflight = initial.preflight("docker")
    OUT.mkdir(parents=True)
    initial.dump(OUT / "frozen.json", locked)
    initial.dump(OUT / "preflight.json", preflight)
    records, seen = [], set()
    timeouts, stop = 0, None
    start = time.perf_counter()

    def persist(finished):
        temporary = OUT / "progress.tmp"
        initial.dump(temporary, {"records": records, "stop": stop, "finished": finished})
        temporary.replace(OUT / "progress.json")

    def call(item, phase, parent=None):
        nonlocal timeouts, stop
        started = time.perf_counter() - start
        if started >= MAX_SECONDS:
            stop = "global_time_limit"
            return None
        session = str(uuid.uuid4()) if parent is None else None
        identifier = item["id"]
        record = initial.invoke("docker", prompt_for(item, phase), OUT / identifier, phase,
                                session_id=session, resume=parent)
        record.update(id=identifier, requested_parent=parent, requested_session=session,
                      start_offset_seconds=round(started, 6))
        raw = read_raw(identifier, phase)
        check, _ = b46.parse_stream(raw)
        timeouts = timeouts + 1 if record["timed_out"] else 0
        stop = inspect_stop(record, check, raw, seen, timeouts)
        if record["session_id"]:
            seen.add(record["session_id"])
        record["invalid_stop"] = stop
        records.append(record)
        persist(False)
        print(json.dumps({"case": identifier, "phase": phase, "status": record["status"],
                          "seconds": record["wall_seconds"], "stop": stop}), flush=True)
        return record

    for item, step in zip(cases(), locked["plan"]):
        first = call(item, "first")
        if stop:
            break
        if initial.valid(first) and grade(first["result_text"], item["answer"])["content"] == "correct":
            for phase in step["branch_order"]:
                call(item, phase, first["session_id"])
                if stop:
                    break
        if stop:
            break
    persist(True)
    print(json.dumps({"calls": len(records), "stop": stop}), flush=True)


def public_record(item, attempt, phase, parent_attempt, seen, timeouts):
    identifier = item["id"]
    assert (identifier, phase) == (attempt["id"], attempt["phase"])
    prompt = source_path(identifier, phase, "prompt.txt").read_text(encoding="utf-8")
    raw = read_raw(identifier, phase)
    assert prompt == prompt_for(item, phase) and initial.sha(prompt) == attempt["prompt_sha256"]
    assert initial.sha(raw) == attempt["raw_sha256"]
    parsed = initial.claude_cli.summarize_run(initial.claude_cli.CliRun(
        attempt["returncode"], raw, "", attempt["wall_seconds"], attempt["timed_out"]))
    for key in ("status", "session_id", "result_text", "permission_denials", "cli_duration_ms"):
        assert attempt[key] == parsed["duration_ms" if key == "cli_duration_ms" else key]
    assert attempt["model_check"] == initial.check_model(parsed, initial.MODEL)
    assert attempt["tool_use_count"] == initial.tool_count(raw)
    cumulative, _ = initial.price_trial(parsed, initial.MODEL)
    assert cumulative == attempt["tokens"] and parsed["cli_total_cost_usd"] == attempt["cli_reported_usd"]
    parent_sid = parent_attempt["session_id"] if parent_attempt else None
    assert attempt["requested_parent"] == parent_sid
    check, result = b46.parse_stream(raw)
    stop = inspect_stop(attempt, check, raw, seen, timeouts)
    assert stop == attempt["invalid_stop"]
    sid = parsed["session_id"]
    if sid:
        seen.add(sid)
    valid = initial.valid(attempt) and stop is None
    if valid and phase == "first":
        assert attempt["requested_session"] == sid
    answer = parsed["result_text"] if valid else None
    return {
        "phase": phase, "status": parsed["status"], "valid": valid, "stop": stop, **check,
        "timed_out": attempt["timed_out"], "model_check": attempt["model_check"]["status"],
        "model_usage_models": sorted(parsed["model_usage"]) if valid and parsed["model_usage"] else [],
        "tool_use_count": attempt["tool_use_count"], "permission_denials": parsed["permission_denials"],
        "start_offset_seconds": attempt["start_offset_seconds"], "wall_seconds": attempt["wall_seconds"],
        "answer_text": answer, "grade": grade(answer, item["answer"]) if valid else None,
        "prompt_sha256": initial.sha(prompt), "raw_sha256": initial.sha(raw),
        "session_sha256": initial.sha(sid) if sid else None,
        "parent_sha256": initial.sha(parent_sid) if parent_sid else None,
        **measurement.tokens_from(result), "model_usage_tokens": cumulative if parsed["model_usage"] else None,
        "cli_cumulative_usd": parsed["cli_total_cost_usd"],
    }


def audit():
    locked = b46.read_json(OUT / "frozen.json")
    assert locked == frozen_state(locked["revision"])
    progress = b46.read_json(OUT / "progress.json")
    assert progress["finished"]
    attempts = iter(progress["records"])
    attempt = next(attempts, None)
    public, seen = [], set()
    timeouts = 0
    for item, step in zip(cases(), locked["plan"]):
        row = {key: item[key] for key in ("id", "group", "level")}
        row.update(dict.fromkeys(PHASES))
        parent_attempt = None
        for phase in ("first", *step["branch_order"]):
            if attempt is None or (phase != "first" and not measurement.correct(row["first"])):
                break
            timeouts = timeouts + 1 if attempt["timed_out"] else 0
            record = public_record(item, attempt, phase, parent_attempt, seen, timeouts)
            parent = None if phase == "first" else row["first"]
            record.update(measurement.reconcile(record, parent))
            row[phase] = record
            if phase == "first":
                parent_attempt = attempt
            attempt = next(attempts, None)
            if record["stop"]:
                assert attempt is None and record["stop"] == progress["stop"]
                break
        public.append(row)
    assert attempt is None
    preflight = b46.read_json(OUT / "preflight.json")
    preflight.pop("auth_volume")
    initial.dump(HERE / "public-runs.json", public)
    initial.dump(HERE / "summary.json", {
        "locked": locked, "preflight": preflight, "stop": progress["stop"], "results": summarize(public)})
    verify()


def summarize(rows):
    eligible = [row for row in rows if measurement.correct(row["first"])]
    paired = [row for row in eligible if all(row[p] and row[p]["valid"] for p in PROMPTS)]
    counts = measurement.condition_counts
    outcomes = Counter({name: 0 for name in ("both", "A_only", "B_only", "neither")})
    for row in paired:
        pair = tuple(measurement.correct(row[p]) for p in PROMPTS)
        outcomes[{(True, True): "both", (True, False): "A_only", (False, True): "B_only",
                  (False, False): "neither"}[pair]] += 1
    metrics = {}
    for field in METRICS:
        known = [row for row in paired if all(row[p][field] is not None for p in PROMPTS)]
        deltas = [round(row["B"][field] - row["A"][field], 10) for row in known]
        metrics[field] = {p: measurement.distribution([row[p][field] for row in known]) for p in PROMPTS}
        metrics[field]["B_minus_A"] = {
            **measurement.distribution(deltas), "increase": sum(x > 0 for x in deltas),
            "decrease": sum(x < 0 for x in deltas), "tie": deltas.count(0),
        }
    aggregates = {}
    for phase in (*PHASES, "all"):
        calls = [row[p] for row in rows for p in PHASES if phase in (p, "all") and row[p] is not None]
        aggregates[phase] = {"calls": len(calls), "usage_delta_matches": sum(r["usage_matches_model_delta"] for r in calls)}
        for field in METRICS:
            values = [r[field] for r in calls if r[field] is not None]
            aggregates[phase][field] = {"n": len(values), "sum": round(sum(values), 10) if values else None}
        aggregates[phase]["token_counts"] = {}
        for name in measurement.TOKEN_FIELDS:
            values = [r["tokens"][name] for r in calls if r["tokens"][name] is not None]
            aggregates[phase]["token_counts"][name] = {"n": len(values), "sum": sum(values) if values else None}
    efficiency = {}
    for phase in PROMPTS:
        success = sum(measurement.correct(row[phase]) and row[phase]["grade"]["format_ok"] for row in paired)
        costs = [row[phase]["api_equivalent_usd"] for row in paired]
        efficiency[phase] = {"success": success, "paired_calls": len(costs), "api_usd_per_success":
                             round(sum(costs) / success, 10) if success and None not in costs else None}
    return {
        "planned_cases": len(rows), "eligible_initial": len(eligible), "complete_pairs": len(paired),
        "first": counts(row["first"] for row in rows),
        "branches": {p: counts(row[p] for row in eligible) for p in PROMPTS},
        "paired_counts": {p: counts(row[p] for row in paired) for p in PROMPTS},
        "by_topic": {topic: {p: counts(row[p] for row in paired if row["group"] == topic) for p in PROMPTS}
                     for topic in sorted({row["group"] for row in rows})},
        "primary": {"outcomes": dict(outcomes), "B_minus_A_rate":
                    (outcomes["B_only"] - outcomes["A_only"]) / len(paired) if paired else None},
        "paired_metrics": metrics, "aggregates": aggregates, "quality_and_cost": efficiency,
    }


def verify():
    rows = b46.read_json(HERE / "public-runs.json")
    summary = b46.read_json(HERE / "summary.json")
    locked = summary["locked"]
    assert locked == frozen_state(locked["revision"])
    assert len(rows) == len(cases())
    seen, start, ended = set(), 0, False
    for item, row, step in zip(cases(), rows, locked["plan"]):
        assert all(item[key] == row[key] for key in ("id", "group", "level"))
        first = row["first"]
        for phase in ("first", *(step["branch_order"] if measurement.correct(first) else ())):
            record = row[phase]
            if record is None:
                ended = True
                continue
            assert not ended and record["phase"] == phase
            assert start <= record["start_offset_seconds"] < MAX_SECONDS
            start = record["start_offset_seconds"]
            parent = first if phase != "first" else None
            assert record["parent_sha256"] == (parent["session_sha256"] if parent else None)
            assert record["prompt_sha256"] == initial.sha(prompt_for(item, phase))
            assert all(record[key] == value for key, value in measurement.reconcile(record, parent).items())
            if record["valid"]:
                assert record["status"] == "ok" and record["model_check"] == "match"
                assert record["init_verified"] and record["num_turns"] == 1 and not record["advertised_tools_or_mcp"]
                assert record["tool_use_count"] == record["permission_denials"] == 0 and not record["stop"]
                assert record["grade"] == grade(record["answer_text"], item["answer"])
                assert record["session_sha256"] and record["session_sha256"] not in seen
            if record["session_sha256"]:
                seen.add(record["session_sha256"])
            if record["stop"]:
                assert record["stop"] == summary["stop"]
                ended = True
        if not measurement.correct(first):
            assert all(row[p] is None for p in PROMPTS)
    assert summary["results"] == summarize(rows)
    print(json.dumps({"verified_cases": len(rows), "complete_pairs": summary["results"]["complete_pairs"],
                      "calls": summary["results"]["aggregates"]["all"]["calls"], "stop": summary["stop"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "audit", "verify"))
    {"run": run, "audit": audit, "verify": verify}[parser.parse_args().mode]()
