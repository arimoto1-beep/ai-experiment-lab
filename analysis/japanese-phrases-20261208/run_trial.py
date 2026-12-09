"""Run #27 with the same subscription-only isolated CLI used by #26."""

import argparse
import os
import subprocess
import sys
import time
import uuid
from decimal import Decimal

from plan import HERE, OUT, frozen, git, load, locked, save

sys.path.insert(0, str(HERE.parent / "haiku-self-assessment-20261207"))
import trial as baseline

TOTAL_SECONDS = 3600


def read_attempt(directory):
    record, public, answer, diagnostic = baseline.isolation.read(directory)
    return record, {**public, **baseline.audit.reconcile(public, None)}, answer, diagnostic


def invoke(directory, prompt):
    session = str(uuid.uuid4())
    name = f"ai-lab-exp027-{session}"
    base = baseline.isolation.command()
    command = [*base[:3], "--name", name, *base[3:-2],
               "--env", f"CLAUDE_CODE_MAX_OUTPUT_TOKENS={baseline.MAX_OUTPUT}",
               "--env", "CLAUDE_CODE_MAX_RETRIES=0",
               "--env", "CLAUDE_CODE_DISABLE_AUTO_MEMORY=1", *base[-2:]]
    args = baseline.initial.args_for(prompt, session_id=session) + ["--no-session-persistence"]
    directory.mkdir()
    (directory / "prompt.txt").write_bytes(prompt.encode("utf-8"))
    request = {"session": session, "parent": None, "started_jst": baseline.stamp()}
    save(directory / "request.json", request)
    result = None
    try:
        result = baseline.cli.invoke(command, args, cwd=None,
                                     env=baseline.cli.child_environment(os.environ), timeout=baseline.TIMEOUT)
    finally:
        if result is None or result.timed_out:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=12, check=False)
    (directory / "stream.jsonl").write_bytes(result.stdout.encode("utf-8"))
    (directory / "stderr.txt").write_bytes(result.stderr.encode("utf-8"))
    save(directory / "request.json", {**request, "returncode": result.returncode,
         "wall_seconds": round(result.wall_seconds, 3), "timed_out": result.timed_out})
    return read_attempt(directory)


def grade_execution(item, source, seen, cost):
    record, row, answer, diagnostic = source
    reason = baseline.stop_reason(record, row, diagnostic, seen)
    if row["prompt_sha256"] != item["prompt_sha256"]:
        reason = "prompt_hash_mismatch"
    if record["session_id"]:
        seen.add(record["session_id"])
    budget = baseline.budget_status(row, cost)
    return {**item, **row, "valid": reason is None, "invalid_reason": reason,
            "budget_status": budget, "answer": answer}


def checkpoint(data):
    path = OUT / "progress.tmp"
    save(path, data)
    path.replace(OUT / "progress.json")


def run():
    plan = frozen()
    revision = git("rev-parse", "HEAD").strip()
    hashes = locked(revision)
    start = time.perf_counter()
    environment = baseline.environment()
    OUT.mkdir(parents=True, exist_ok=False)
    data = {"preregistration": revision, "files_sha256_lf": hashes,
            "environment": {**environment, "auto_memory_disabled_setting": True,
                            "session_persistence": False, "tools": [], "mcp_servers": []},
            "started_jst": baseline.stamp(), "attempted": [], "stop": None, "in_flight": None,
            "finished": False, "retries": 0, "human_interventions_during_run": 0}
    checkpoint(data)
    seen = set()
    cost = Decimal(0)
    for item in plan["schedule"]:
        elapsed = time.perf_counter() - start
        if TOTAL_SECONDS - elapsed < baseline.TIMEOUT + 12:
            data["stop"] = "global_time_limit"
            break
        if cost + baseline.RESERVE > baseline.COST_LIMIT:
            data["stop"] = "api_budget_reserve"
            break
        data["in_flight"] = item["id"]
        checkpoint(data)
        source = invoke(OUT / item["id"], plan["prompts"][item["case"]])
        row = grade_execution(item, source, seen, cost)
        data["attempted"].append({**row, "start_offset_seconds": round(elapsed, 3)})
        data["in_flight"] = None
        if row["api_equivalent_usd"] is not None:
            cost += Decimal(str(row["api_equivalent_usd"]))
        data["stop"] = row["invalid_reason"] or row["budget_status"]
        checkpoint(data)
        print(len(data["attempted"]), item["id"], row["status"], row["wall_seconds"],
              f"USD {cost}", data["stop"], flush=True)
        if data["stop"]:
            break
    data.update(finished=True, stopped_jst=baseline.stamp(), elapsed_seconds=round(time.perf_counter() - start, 3))
    checkpoint(data)


def audit_raw():
    data = load(OUT / "progress.json")
    assert data["files_sha256_lf"] == locked(data["preregistration"])
    plan = frozen()
    seen = set()
    cost = Decimal(0)
    for item, row in zip(plan["schedule"], data["attempted"]):
        directory = OUT / item["id"]
        assert directory.joinpath("prompt.txt").read_bytes().decode("utf-8") == plan["prompts"][item["case"]]
        checked = grade_execution(item, read_attempt(directory), seen, cost)
        assert row == {**checked, "start_offset_seconds": row["start_offset_seconds"]}, item["id"]
        if row["api_equivalent_usd"] is not None:
            cost += Decimal(str(row["api_equivalent_usd"]))
    save(HERE / "public-runs.json", data)
    print(f'Raw recheck: {len(data["attempted"])} attempts, USD {cost}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "run", "audit"))
    mode = parser.parse_args().mode
    if mode == "preflight":
        print(baseline.environment())
    elif mode == "run":
        run()
    else:
        audit_raw()
