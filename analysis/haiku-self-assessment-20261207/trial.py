"""Run the preregistered single-turn benchmark using the existing isolated CLI."""

import argparse
import os
import subprocess
import time
import uuid
from datetime import datetime
from decimal import Decimal

from design import HERE, ROOT, frozen, save, sha

import sys
sys.path.insert(0, str(HERE.parent / "system-prompt-20261204"))
import isolation

initial, cli, audit = isolation.initial, isolation.cli, isolation.audit
OUT = ROOT / "results/haiku_self_assessment_20261207"
VERSION = "2.1.302 (Claude Code)"
TIMEOUT = 120
TOTAL_SECONDS = 7200
COST_LIMIT = Decimal("1")
RESERVE = Decimal("0.05")
MAX_OUTPUT = 8192
SHORT_PROMPT_LIMIT = 100_000
PINNED = ("design.py", "trial.py", "summarize.py", "test_experiment.py",
          "preregistration.md", "tasks.json", "requests.json")


def git_text(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def locked_revision():
    revision = git_text("rev-parse", "HEAD").strip()
    files = {}
    for name in PINNED:
        path = HERE / name
        contents = path.read_text(encoding="utf-8")
        if contents != git_text("show", f"{revision}:{path.relative_to(ROOT).as_posix()}"):
            raise RuntimeError(f"Preregistration file differs from HEAD: {name}")
        files[name] = sha(contents)
    return revision, files


def environment():
    env = initial.preflight("docker")
    env.pop("auth_volume")
    if env["cli_version"] != VERSION or env["auth_method"] != "claude.ai":
        raise RuntimeError("CLI version or subscription authentication differs from the frozen design")
    return {**env, "model": initial.MODEL, "effort": initial.EFFORT,
            "max_output_tokens": MAX_OUTPUT, "transport_retries_setting": 0,
            "system_prompt": "standard", "timezone": "Asia/Tokyo"}


def stamp():
    return datetime.now(isolation.JST).isoformat(timespec="milliseconds")


def call(item, offset, timeout):
    directory = OUT / item["id"]
    directory.mkdir()
    session = str(uuid.uuid4())
    name = f"ai-lab-exp026-{session}"
    base = isolation.command()
    command = [*base[:3], "--name", name, *base[3:-2],
               "--env", f"CLAUDE_CODE_MAX_OUTPUT_TOKENS={MAX_OUTPUT}",
               "--env", "CLAUDE_CODE_MAX_RETRIES=0", *base[-2:]]
    args = initial.args_for(item["prompt"], session_id=session) + ["--no-session-persistence"]
    request = {"session": session, "parent": None, "started_jst": stamp()}
    save(directory / "request.json", request)
    now = time.perf_counter()
    try:
        result = cli.invoke(command, args, cwd=None, env=cli.child_environment(os.environ),
                            timeout=timeout)
    finally:
        if time.perf_counter() - now >= timeout:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=12, check=False)
    (directory / "prompt.txt").write_bytes(item["prompt"].encode("utf-8"))
    (directory / "stream.jsonl").write_bytes(result.stdout.encode("utf-8"))
    (directory / "stderr.txt").write_bytes(result.stderr.encode("utf-8"))
    save(directory / "request.json", {**request, "returncode": result.returncode,
         "wall_seconds": round(result.wall_seconds, 3), "timed_out": result.timed_out})
    record, public, answer, diagnostic = isolation.read(directory)
    return record, {**public, **audit.reconcile(public, None),
                    "start_offset_seconds": round(offset, 3)}, answer, diagnostic


def stop_reason(record, public, diagnostic, seen):
    reason = isolation.b46.stop_reason(record, public, seen, int(record["timed_out"]), diagnostic)
    if reason:
        return reason
    if record["status"] != "ok":
        return "timeout" if record["timed_out"] else "execution_error"
    if (public["init_model"] != initial.MODEL or public["init_version"] != VERSION.split()[0]
            or public["reported_effort"] not in (None, initial.EFFORT)):
        return "unexpected_model_version_or_effort"
    if (not public["workdir_verified"] or not public["output_style_default"]
            or public["permission_mode"] != "dontAsk"
            or any(public[key] for key in ("custom_plugins", "custom_agents", "skills"))):
        return "unexpected_context_or_permissions"
    return None


def budget_status(public, cumulative):
    cost = public["api_equivalent_usd"]
    tokens = public["tokens"]
    if cost is None or not public["usage_matches_model_delta"]:
        return "unreconciled_usage"
    prompt = tokens["input"] + tokens["cache_read"] + tokens["cache_write"]
    if (prompt > SHORT_PROMPT_LIMIT or tokens["output"] > MAX_OUTPUT
            or Decimal(str(cost)) > RESERVE or cumulative + Decimal(str(cost)) > COST_LIMIT):
        return "budget_assumption_failed"
    return None


def save_progress(payload):
    temporary = OUT / "progress.tmp"
    save(temporary, payload)
    temporary.replace(OUT / "progress.json")


def run():
    _, schedule = frozen()
    assert len(schedule) == 48
    revision, hashes = locked_revision()
    start = time.perf_counter()
    env = environment()
    OUT.mkdir(parents=True, exist_ok=False)
    payload = {"preregistration": revision, "files_sha256_lf": hashes, "environment": env,
               "started_jst": stamp(), "attempted": [], "stop": None, "finished": False,
               "retries": 0, "human_interventions": 0}
    save_progress(payload)
    seen = set()
    cost = Decimal(0)
    for item in schedule:
        elapsed = time.perf_counter() - start
        if TOTAL_SECONDS - elapsed < TIMEOUT:
            payload["stop"] = "global_time_limit"
            break
        if cost + RESERVE > COST_LIMIT:
            payload["stop"] = "api_budget_reserve"
            break
        record, row, answer, diagnostic = call(item, elapsed, TIMEOUT)
        reason = stop_reason(record, row, diagnostic, seen)
        budget = budget_status(row, cost)
        if record["session_id"]:
            seen.add(record["session_id"])
        payload["attempted"].append({**{k: item[k] for k in ("id", "task", "phase")}, **row,
                                     "valid": reason is None, "invalid_reason": reason,
                                     "budget_status": budget, "answer": answer})
        if row["api_equivalent_usd"] is not None:
            cost += Decimal(str(row["api_equivalent_usd"]))
        payload["stop"] = reason or budget
        save_progress(payload)
        print(len(payload["attempted"]), item["id"], row["status"], row["wall_seconds"],
              f"USD {cost}", payload["stop"], flush=True)
        if payload["stop"]:
            break
    payload.update(finished=True, stopped_jst=stamp(),
                   elapsed_seconds=round(time.perf_counter() - start, 3))
    save_progress(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("preflight", "run"))
    if parser.parse_args().mode == "run":
        run()
    else:
        print(environment())
