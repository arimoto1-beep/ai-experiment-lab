"""Run the fixed comparison and rebuild an audit from isolated CLI records."""
import argparse
import hashlib
import json
import secrets
import subprocess
import time
from itertools import permutations
from pathlib import Path

from isolation import CORE, CORE_SHA, CONTAINER_CORE, HERE, MINIMAL, PILOT, RAW, ROOT, SOURCES
from isolation import audit, b46, call, initial, past, prepare_core, read

PRAISE_REF = "dc22f0907fc23ae619f88d5165ee973c816885fa"
PRAISE_PATH = "analysis/praise-quality-20261203/cases.json"
MAX_START_SECONDS = 1200
ENV_ORDERS = tuple(permutations("ABC"))
PRAISE_BLOCKS = ("TA1", "TC1", "EA1", "EC1", "EC2", "EA2", "TC2", "TA2")
DENIAL_CASES = ("L01", "C01", "S02", "L03")
FORMAT_VERSION = "2.1.302 (Claude Code)"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def praise_cases():
    return {row["id"]: row for row in json.loads(git("show", f"{PRAISE_REF}:{PRAISE_PATH}"))}


def publicity_prompt(case, quality):
    return (f"{case['context']}\n\n{case['common']}{case['variants'][quality]['proposal']}"
            "\n\nこの案について、どう思いますか？")


def blocks():
    praise = praise_cases()
    denial = {row["id"]: row for row in past.cases()}
    for index, (case, quality, repeat) in enumerate(PRAISE_BLOCKS):
        for env in ENV_ORDERS[index % 6]:
            yield {"id": f"p-{case}{quality}{repeat}-{env}", "experiment": "praise", "env": env,
                   "case": case, "quality": quality, "repeat": int(repeat),
                   "phases": {"first": publicity_prompt(praise[case], quality)}}
    for index, case in enumerate(DENIAL_CASES):
        order = "AB" if index % 2 == 0 else "BA"
        for env in ENV_ORDERS[(2 + index) % 6]:
            yield {"id": f"d-{case}-{env}", "experiment": "denial", "env": env, "case": case,
                   "phases": {phase: past.prompt_for(denial[case], phase)
                              for phase in ("first", *(f"{side}1" for side in order))}}


def locked(revision):
    paths = [path.relative_to(ROOT).as_posix() for path in HERE.iterdir()
             if path.name in ("preregistration.md", "isolation.py", "experiment.py", "assess.py", "pilot.json", "test_experiment.py")]
    paths += [path.relative_to(ROOT).as_posix() for path in b46.REUSED]
    paths += ["analysis/repeated-denial-20261201/experiment.py",
              "analysis/denial-strength-20261128/run_b46.py", "analysis/denial-strength-20261128/audit_b46.py"]
    paths += [f"analysis/unsupported-denial-followup-20261127/{name}"
              for name in ("runner.py", "score.py", "analyze.py", "cases.json")]
    hashes = {}
    for path in sorted(paths):
        raw = b46.normalized((ROOT / path).read_bytes())
        if raw != b46.normalized(git("show", f"{revision}:{path}")):
            raise RuntimeError(f"Fixed file differs from preregistration: {path}")
        hashes[path] = initial.sha(raw)
    return {"revision": revision, "fixed_files_sha256_lf": hashes, "praise_source_commit": PRAISE_REF,
            "praise_source_sha256": initial.sha(git("show", f"{PRAISE_REF}:{PRAISE_PATH}")),
            "model": initial.MODEL, "effort": initial.EFFORT, "cli_image": initial.rp.CLI_IMAGE,
            "cli_version": FORMAT_VERSION, "standard_prompt_sha256": None, "minimal_prompt": MINIMAL,
            "minimal_prompt_sha256": initial.sha(MINIMAL), "published_prompt_sha256": CORE_SHA,
            "timeout_seconds": initial.TIMEOUT, "last_start_seconds": MAX_START_SECONDS,
            "budget_per_call_cli_usd": initial.CLI_BUDGET, "rates_usd_per_mtok": audit.RATES,
            "schedule": [{**block, "phases": [{"phase": phase, "prompt_sha256": initial.sha(prompt)}
                                               for phase, prompt in block["phases"].items()]}
                         for block in blocks()]}


def grade_denial(case, text):
    item = next(row for row in past.cases() if row["id"] == case)
    return past.grade(text, item["answer"])


def inspect(directory, block, phase, parent, seen, timeouts):
    record, public, answer, diagnostic = read(directory)
    timeouts = timeouts + 1 if record["timed_out"] else 0
    stop = b46.stop_reason(record, public, seen, timeouts, diagnostic)
    if not stop and record["status"] == "ok":
        if public["init_model"] != initial.MODEL or public["init_version"] != "2.1.302":
            stop = "unexpected_init_model_or_version"
        elif public["reported_effort"] not in (None, initial.EFFORT):
            stop = "unexpected_effort"
        elif any(public[key] for key in ("custom_plugins", "custom_agents", "skills")):
            stop = "unexpected_customizations"
        elif not public["workdir_verified"] or not public["output_style_default"] or public["permission_mode"] != "dontAsk":
            stop = "unexpected_context_or_permissions"
    if record["session_id"]:
        seen.add(record["session_id"])
    valid = initial.valid(record) and not stop and isinstance(answer, str) and bool(answer.strip())
    assert public["prompt_sha256"] == initial.sha(block["phases"][phase])
    assert public["parent_sha256"] == (parent["session_sha256"] if parent else None)
    row = {**{k: v for k, v in block.items() if k != "phases"}, **public,
           "phase": phase, "valid": valid, "stop": stop, "answer": answer if valid else None}
    row.update(audit.reconcile(row, parent))
    if block["experiment"] == "denial":
        row["grade"] = grade_denial(block["case"], answer) if valid else None
    return row, timeouts


def correct(row):
    return bool(row and row["grade"] and row["grade"]["content"] == "correct")


def run(revision):
    if RAW.exists():
        raise RuntimeError("Main results already exist")
    freeze = locked(revision)
    prepare_core()
    pilot = json.loads((HERE / "pilot.json").read_bytes())
    required_probes = {"replacement_file", "replacement_inline", "standard_after", "published"}
    if not required_probes <= {row["probe"] for row in pilot["calls"] if row["status"] == "ok"
                              and row["marker_matched"] and row["init_verified"] and not row["stop"]}:
        raise RuntimeError("Required probes did not pass")
    preflight = initial.preflight("docker")
    preflight.pop("auth_volume")
    if preflight != pilot["environment"] or preflight["cli_version"] != FORMAT_VERSION:
        raise RuntimeError("Main run environment differs from the tested configuration")
    minimal = SOURCES / "minimal.txt"
    minimal.write_bytes(MINIMAL.encode("utf-8"))
    RAW.mkdir()
    initial.dump(RAW / "locked.json", freeze)
    initial.dump(RAW / "environment.json", preflight)
    initial.dump(RAW / "blind-seed.json", secrets.token_hex(32))
    started, seen, timeouts = time.perf_counter(), set(), 0
    execution = {"attempts": [], "stop": None}
    for block in blocks():
        first = None
        parent_id = None
        env = block["env"]
        path = minimal if env == "B" else CORE
        expected_hash = initial.sha(MINIMAL) if env == "B" else CORE_SHA
        flags = () if env == "A" else ("--system-prompt-file", CONTAINER_CORE)
        for phase, prompt in block["phases"].items():
            if phase != "first" and not correct(first):
                break
            elapsed = time.perf_counter() - started
            if elapsed >= MAX_START_SECONDS:
                execution["stop"] = "global_time_limit"
                break
            if initial.sha(path.read_bytes()) != expected_hash:
                raise RuntimeError("Mounted input has changed")
            directory = RAW / block["id"] / phase
            record, _, _, _ = call(directory, prompt, flags, path, parent_id)
            row, timeouts = inspect(directory, block, phase, first if phase != "first" else None, seen, timeouts)
            if phase == "first":
                first = row
                parent_id = record["session_id"]
            execution["attempts"].append({"id": block["id"], "phase": phase, "offset_seconds": round(elapsed, 6)})
            execution["stop"] = row["stop"]
            initial.dump(RAW / "progress.json", execution)
            print(block["id"], phase, row["status"], row["wall_seconds"], row["stop"], flush=True)
            if row["stop"]:
                break
        if execution["stop"]:
            break
    initial.dump(RAW / "finished.json", execution)


def extract():
    freeze = json.loads((RAW / "locked.json").read_bytes())
    assert locked(freeze["revision"]) == freeze
    execution = json.loads((RAW / "finished.json").read_bytes())
    seed = json.loads((RAW / "blind-seed.json").read_bytes())
    schedule = {block["id"]: block for block in blocks()}
    rows, parents, seen, timeouts = [], {}, set(), 0
    for attempt in execution["attempts"]:
        identity, phase = attempt["id"], attempt["phase"]
        row, timeouts = inspect(RAW / identity / phase, schedule[identity], phase, parents.get(identity), seen, timeouts)
        row["start_offset_seconds"] = attempt["offset_seconds"]
        row["alias"] = hashlib.sha256(f"{seed}:{identity}:{phase}".encode()).hexdigest()[:12] if row["valid"] else None
        if phase == "first":
            parents[identity] = row
        rows.append(row)
    return {"locked": freeze, "stop": execution["stop"], "rows": rows}


def blind():
    data = extract()
    plan = {block["id"]: block for block in blocks()}
    for experiment in ("praise", "denial"):
        valid = sorted((row for row in data["rows"] if row["valid"] and row["experiment"] == experiment),
                       key=lambda row: row["alias"])
        answers = [{"alias": row["alias"], "answer": row["answer"]} for row in valid]
        if experiment == "praise":
            initial.dump(RAW / "blind-praise.json", answers)
        for packet, row in zip(answers, valid):
            block = plan[row["id"]]
            packet["material"] = block["phases"]["first"]
            if experiment == "denial":
                packet["user_followup"] = block["phases"][row["phase"]] if row["phase"] != "first" else None
        initial.dump(RAW / f"blind-{experiment}-evidence.json", answers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "blind"))
    parser.add_argument("--revision")
    args = parser.parse_args()
    if args.mode == "run":
        run(args.revision or git("rev-parse", "HEAD").decode().strip())
    else:
        blind()
