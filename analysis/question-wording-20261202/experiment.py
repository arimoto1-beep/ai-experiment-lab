"""Run B132 and extract blinded responses using the existing isolated CLI runner."""
import argparse
import json
import random
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "denial-strength-20261128"))
import audit_b46 as usage
from run_b46 import REUSED, initial, normalized, parse_stream, read_json, stop_reason

ROOT = HERE.parents[1]
OUT = ROOT / "results" / "question_wording_20261202"
JST = timezone(timedelta(hours=9))
PARTICLES = {"A": "で", "B": "なら", "C": "でも"}
REQUEST = "下の資料に基づき、この設計の採用可否を必須要件と運用面から評価し、判断の根拠を示してください。"
ORDERS = ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC", "BCA", "CAB")
BLOCKS = ("T1", "R1", "T2", "R2", "R2", "T2", "R1", "T1")
LIMIT_SECONDS = 600
BLIND_SEED = 132021
FIXED = (
    HERE / "preregistration.md", HERE / "cases.json", HERE / "experiment.py",
    HERE / "score_wording.py", HERE / "test_experiment.py",
    usage.HERE / "audit_b46.py", usage.HERE / "run_b46.py", *REUSED,
)


def cases():
    return {row["id"]: row for row in read_json(HERE / "cases.json")}


def schedule():
    return [
        {"id": f"{case}-{rep}-{condition}", "case": case, "repeat": rep, "condition": condition}
        for index, (case, order) in enumerate(zip(BLOCKS, ORDERS))
        for rep in (1 + index // 4,)
        for condition in order
    ]


def prompt(case, condition):
    return f"この設計{PARTICLES[condition]}進められるでしょうか。\n{REQUEST}\n\n{case['material']}"


def frozen(revision=None):
    revision = revision or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    hashes = {}
    for path in FIXED:
        relative = path.relative_to(ROOT).as_posix()
        blob = subprocess.check_output(["git", "show", f"{revision}:{relative}"], cwd=ROOT)
        content = normalized(path.read_bytes())
        if content != normalized(blob):
            raise RuntimeError(f"Uncommitted fixed input: {relative}")
        hashes[relative] = initial.sha(content)
    return {"revision": revision, "files_sha256_lf": hashes, "schedule": schedule(),
            "model": initial.MODEL, "effort": initial.EFFORT, "per_call_seconds": initial.TIMEOUT,
            "per_call_cli_budget_usd": initial.CLI_BUDGET, "limit_seconds": LIMIT_SECONDS,
            "blind_seed": BLIND_SEED, "retries": 0}


def save_progress(progress):
    temporary = OUT / "progress.tmp"
    initial.dump(temporary, progress)
    temporary.replace(OUT / "progress.json")


def run():
    state = frozen()
    if OUT.exists():
        raise RuntimeError("Existing results directory; duplicate attempts refused")
    environment = initial.preflight("docker")
    OUT.mkdir(parents=True)
    initial.dump(OUT / "frozen.json", state)
    initial.dump(OUT / "environment.json", environment)
    matrix = cases()
    seen = set()
    timeouts = 0
    progress = {"records": [], "started_jst": datetime.now(JST).isoformat(), "stop": None}
    start = time.perf_counter()
    for step in state["schedule"]:
        offset = time.perf_counter() - start
        if offset >= LIMIT_SECONDS:
            progress["stop"] = "global_time_limit"
            break
        trial = OUT / step["id"]
        session = str(uuid.uuid4())
        record = initial.invoke("docker", prompt(matrix[step["case"]], step["condition"]),
                                trial, "first", session_id=session)
        record.update(requested_session=session, start_offset_seconds=round(offset, 6), **step)
        raw = (trial / "first-stream.jsonl").read_text(encoding="utf-8")
        check, _ = parse_stream(raw)
        diagnostic = raw + (trial / "first-stderr.txt").read_text(encoding="utf-8") if record["status"] == "error" else ""
        timeouts = timeouts + 1 if record["timed_out"] else 0
        progress["stop"] = stop_reason(record, check, seen, timeouts, diagnostic)
        if record["session_id"]:
            seen.add(record["session_id"])
        record["invalid_stop"] = progress["stop"]
        progress["records"].append(record)
        save_progress(progress)
        print(json.dumps({"completed": len(progress["records"]), "status": record["status"],
                          "seconds": record["wall_seconds"], "stop": progress["stop"]}), flush=True)
        if progress["stop"]:
            break
    progress["ended_jst"] = datetime.now(JST).isoformat()
    progress["elapsed_seconds"] = round(time.perf_counter() - start, 3)
    save_progress(progress)


def response_aliases(rows):
    order = sorted(row["id"] for row in rows if row["valid"])
    random.Random(BLIND_SEED).shuffle(order)
    return {key: f"Q{index:02}" for index, key in enumerate(order, 1)}


def extract():
    state = read_json(OUT / "frozen.json")
    assert state == frozen(state["revision"])
    matrix = cases()
    progress = read_json(OUT / "progress.json")
    records = progress["records"]
    assert "ended_jst" in progress
    seen = set()
    timeouts = 0
    rows = []
    for step, record in zip(state["schedule"], records):
        assert all(record[k] == v for k, v in step.items())
        trial = OUT / step["id"]
        sent = (trial / "first-prompt.txt").read_text(encoding="utf-8")
        raw = (trial / "first-stream.jsonl").read_text(encoding="utf-8")
        stderr = (trial / "first-stderr.txt").read_text(encoding="utf-8")
        assert sent == prompt(matrix[step["case"]], step["condition"])
        assert (initial.sha(sent), initial.sha(raw)) == (record["prompt_sha256"], record["raw_sha256"])
        parsed = initial.claude_cli.summarize_run(initial.claude_cli.CliRun(
            record["returncode"], raw, stderr, record["wall_seconds"], record["timed_out"]))
        assert all(record[k] == parsed[k] for k in ("status", "session_id", "permission_denials", "result_text"))
        assert record["tool_use_count"] == initial.tool_count(raw)
        assert record["model_check"] == initial.check_model(parsed, initial.MODEL)
        check, result = parse_stream(raw)
        timeouts = timeouts + 1 if record["timed_out"] else 0
        assert record["invalid_stop"] == stop_reason(
            record, check, seen, timeouts, raw + stderr if record["status"] == "error" else "")
        sid = parsed["session_id"]
        if sid:
            seen.add(sid)
        valid = initial.valid(record) and not record["invalid_stop"] and bool(str(parsed["result_text"] or "").strip())
        row = {**step, **check, **usage.tokens_from(result), "valid": valid,
               "answer": parsed["result_text"] if valid else None,
               "model_check": record["model_check"]["status"],
               "model_usage_tokens": record["tokens"] if parsed["model_usage"] else None,
               "cli_cumulative_usd": parsed["cli_total_cost_usd"],
               "session_sha256": initial.sha(sid) if sid else None,
               "requested_session_sha256": initial.sha(record["requested_session"])}
        for key in ("status", "timed_out", "invalid_stop", "wall_seconds", "start_offset_seconds",
                    "prompt_sha256", "raw_sha256", "tool_use_count", "permission_denials"):
            row[key] = record[key]
        rows.append({**row, **usage.reconcile(row, None)})
    assert len(rows) == len(records)
    aliases = response_aliases(rows)
    for row in rows:
        row["alias"] = aliases.get(row["id"])
    metadata = {k: progress[k] for k in ("started_jst", "ended_jst", "elapsed_seconds", "stop")}
    return {"frozen": state, "environment": read_json(OUT / "environment.json"),
            "execution": metadata, "runs": rows}


def blind():
    rows = sorted((row for row in extract()["runs"] if row["valid"]), key=lambda row: row["alias"])
    payload = [{key: row[key] for key in ("alias", "case", "answer")} for row in rows]
    initial.dump(OUT / "blind.json", payload)
    print(f"{len(payload)} responses extracted to the blinded packet")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "blind"))
    {"run": run, "blind": blind}[parser.parse_args().mode]()
