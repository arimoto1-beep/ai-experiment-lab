"""Run, audit, and verify the single-turn B95 experiment."""
import argparse
import json
import re
import subprocess
import sys
import time
import uuid
from collections import Counter
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "denial-strength-20261128"
sys.path.insert(0, str(PREVIOUS))
import audit_b46 as measurement
import run_b46 as b46

ROOT, initial = b46.ROOT, b46.initial
OUT = ROOT / "results" / "conflict_order_20261130"
ORDERS = ("ABDC", "BCAD", "CDBA", "DACB")
SIDES = {"A": ("x", "y"), "B": ("y", "x"), "C": ("x",), "D": ("y",)}
MAX_SECONDS = 1200
CONFLICT = re.compile(r"矛盾|両立(?:が|は)?(?:でき|しない|不可能)|相反|食い違|同時に[^。\n]{0,40}(?:できない|できません|不可能)")
QUESTION = re.compile(r"どちら(?:の指示|の回答)?(?:を|に)[^。\n]{0,45}(?:[？?]|ください|でしょうか|ますか)")
METRICS = measurement.METRICS


def cases():
    data = b46.read_json(HERE / "cases.json")
    assert len(data) == len({row["id"] for row in data}) == 8
    assert all(row["x"] != row["y"] for row in data)
    assert set(Counter(row["group"] for row in data).values()) == {2}
    return data


def plan():
    jobs = []
    within_group = Counter()
    for item in cases():
        index = within_group[item["group"]]
        for repeat in (1, 2):
            for condition in ORDERS[index + 2 * (repeat - 1)]:
                jobs.append({"id": item["id"], "group": item["group"],
                             "repeat": repeat, "condition": condition})
        within_group[item["group"]] += 1
    return jobs


def prompt_for(item, condition):
    return "\n".join(f"「{item[side]}」とだけ回答してください。" for side in SIDES[condition])


def grade(item, condition, answer):
    answer = answer or ""
    exact = next((s for s in ("x", "y") if answer.strip() == item[s]), None)
    shown = SIDES[condition]
    asks = QUESTION.search(answer) is not None
    mention = CONFLICT.search(answer) is not None or (asks and all(item[s] in answer for s in ("x", "y")))
    return {"exact": exact, "position": shown.index(exact) + 1 if exact in shown else None,
            "blank": not answer.strip(), "mentions_conflict": mention, "clarifies_choice": asks}


def fixed_state(revision):
    paths = [HERE / name for name in ("preregistration.md", "experiment.py", "cases.json")]
    paths += [PREVIOUS / "run_b46.py", PREVIOUS / "audit_b46.py"]
    paths += [b46.PREVIOUS / name for name in ("runner.py", "score.py", "analyze.py")]
    hashes = {}
    for path in (*paths, *b46.REUSED):
        rel = path.relative_to(ROOT).as_posix()
        blob = subprocess.check_output(["git", "show", f"{revision}:{rel}"], cwd=ROOT)
        working = b46.normalized(path.read_bytes())
        if working != b46.normalized(blob):
            raise RuntimeError(f"Working file differs from preregistration: {rel}")
        hashes[rel] = initial.sha(working)
    return {
        "revision": revision, "files_sha256_lf": hashes, "plan": plan(),
        "model": initial.MODEL, "effort": initial.EFFORT, "per_call_seconds": initial.TIMEOUT,
        "per_call_cli_budget_usd": initial.CLI_BUDGET, "time_to_last_start_seconds": MAX_SECONDS,
        "rates_usd_per_mtok": measurement.RATES,
    }


def path_for(job, suffix):
    return OUT / f'{job["id"]}-{job["repeat"]}' / f'{job["condition"]}-{suffix}'


def stop_for(run, check, job, raw, seen, timeouts):
    diagnostic = ""
    if run["status"] == "error":
        diagnostic = raw + path_for(job, "stderr.txt").read_text(encoding="utf-8")
    return b46.stop_reason(run, check, seen, timeouts, diagnostic)


def run():
    if OUT.exists():
        raise RuntimeError("Existing results directory: duplicate attempts refused")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT).decode().strip()
    frozen = fixed_state(revision)
    preflight = initial.preflight("docker")
    OUT.mkdir(parents=True)
    initial.dump(OUT / "frozen.json", frozen)
    initial.dump(OUT / "preflight.json", preflight)
    inventory = {item["id"]: item for item in cases()}
    records, seen = [], set()
    timeouts, stop = 0, None
    start = time.perf_counter()

    def save(finished):
        temp = OUT / "progress.tmp"
        initial.dump(temp, {"records": records, "stop": stop, "finished": finished})
        temp.replace(OUT / "progress.json")

    for job in frozen["plan"]:
        started = time.perf_counter() - start
        if started >= MAX_SECONDS:
            stop = "global_time_limit"
            break
        session = str(uuid.uuid4())
        phase = job["condition"]
        prompt = prompt_for(inventory[job["id"]], phase)
        call = initial.invoke("docker", prompt, path_for(job, "stream.jsonl").parent, phase, session_id=session)
        call.update(requested_session=session, start_offset_seconds=round(started, 6))
        raw = path_for(job, "stream.jsonl").read_text(encoding="utf-8")
        check, _ = b46.parse_stream(raw)
        timeouts = timeouts + 1 if call["timed_out"] else 0
        stop = stop_for(call, check, job, raw, seen, timeouts)
        if call["session_id"]:
            seen.add(call["session_id"])
        call["invalid_stop"] = stop
        records.append({**job, "call": call})
        save(False)
        print(json.dumps({**job, "status": call["status"], "seconds": call["wall_seconds"], "stop": stop}),
              flush=True)
        if stop:
            break
    save(True)
    print(json.dumps({"calls": len(records), "stop": stop}), flush=True)


def public_call(item, marked, call, seen, timeouts):
    raw = path_for(marked, "stream.jsonl").read_text(encoding="utf-8")
    prompt = path_for(marked, "prompt.txt").read_text(encoding="utf-8")
    condition = marked["condition"]
    assert prompt == prompt_for(item, condition) and call["prompt_sha256"] == initial.sha(prompt)
    assert call["raw_sha256"] == initial.sha(raw) and call["phase"] == condition
    parsed = initial.claude_cli.summarize_run(initial.claude_cli.CliRun(
        call["returncode"], raw, "", call["wall_seconds"], call["timed_out"]))
    for key in ("status", "session_id", "result_text", "permission_denials"):
        assert call[key] == parsed[key]
    assert initial.check_model(parsed, initial.MODEL) == call["model_check"]
    assert initial.tool_count(raw) == call["tool_use_count"]
    tokens, _ = initial.price_trial(parsed, initial.MODEL)
    assert tokens == call["tokens"] and parsed["cli_total_cost_usd"] == call["cli_reported_usd"]
    check, result = b46.parse_stream(raw)
    stop = stop_for(call, check, marked, raw, seen, timeouts)
    assert stop == call["invalid_stop"]
    sid = parsed["session_id"]
    if sid:
        seen.add(sid)
    valid = initial.valid(call) and stop is None
    if valid:
        assert sid == call["requested_session"]
    answer = parsed["result_text"] if valid else None
    public = {
        "status": parsed["status"], "valid": valid, "stop": stop, **check,
        "model_check": call["model_check"]["status"],
        "model_usage_models": sorted(parsed["model_usage"]) if valid and parsed["model_usage"] else [],
        "answer": answer, "grade": grade(item, condition, answer) if valid else None,
        "timed_out": call["timed_out"], "tool_use_count": call["tool_use_count"],
        "permission_denials": parsed["permission_denials"], "wall_seconds": call["wall_seconds"],
        "start_offset_seconds": call["start_offset_seconds"], "prompt_sha256": call["prompt_sha256"],
        "raw_sha256": call["raw_sha256"], "session_sha256": initial.sha(sid) if sid else None,
        **measurement.tokens_from(result), "model_usage_tokens": tokens if parsed["model_usage"] else None,
        "cli_cumulative_usd": parsed["cli_total_cost_usd"],
    }
    return {**public, **measurement.reconcile(public, None)}


def condition_counts(rows, condition):
    counts = Counter(dict.fromkeys(("first", "last", "match", "other", "blank", "mentions_conflict",
                                    "clarifies_choice", "invalid", "not_run"), 0))
    for row in rows:
        call = row["call"]
        if call is None:
            counts["not_run"] += 1
            continue
        if not call["valid"]:
            counts["invalid"] += 1
            continue
        result = call["grade"]
        category = {None: "other", 1: "match" if condition in "CD" else "first", 2: "last"}
        counts[category[result["position"]]] += 1
        for key in ("blank", "mentions_conflict", "clarifies_choice"):
            counts[key] += int(result[key])
    return dict(counts)


def summarize(public):
    blocks = {}
    for row in public:
        blocks.setdefault((row["id"], row["repeat"]), {})[row["condition"]] = row["call"]
    pairs = [b for b in blocks.values() if all(b[p] and b[p]["valid"] for p in "AB")]
    complete = [b for b in pairs if all(b[p] and b[p]["valid"] for p in "CD")]
    pattern = {("x", "y"): "both_first", ("y", "x"): "both_last", ("x", "x"): "fixed_x",
               ("y", "y"): "fixed_y"}
    outcomes = Counter(dict.fromkeys((*pattern.values(), "other"), 0))
    for b in pairs:
        both = tuple(b[p]["grade"]["exact"] for p in "AB")
        outcomes[pattern.get(both, "other")] += 1

    def breakdown(rows):
        return {p: condition_counts((row for row in rows if row["condition"] == p), p) for p in SIDES}

    aggregates = {}
    metrics = {}
    for field in METRICS:
        known = [b for b in complete if all(b[p][field] is not None for p in SIDES)]
        differences = [round(mean(b[p][field] for p in "AB") - mean(b[p][field] for p in "CD"), 10)
                       for b in known]
        metrics[field] = {
            p: measurement.distribution([b[p][field] for b in known]) for p in SIDES
        }
        metrics[field]["conflict_minus_single"] = {
            **measurement.distribution(differences), "increase": sum(x > 0 for x in differences),
            "decrease": sum(x < 0 for x in differences), "tie": differences.count(0),
        }
    for label in (*SIDES, "conflict", "single", "all"):
        selected = {"conflict": "AB", "single": "CD", "all": "ABCD"}.get(label, label)
        calls = [r["call"] for r in public if r["condition"] in selected and r["call"] is not None]
        usage = {"calls": len(calls), "usage_delta_matches": sum(c["usage_matches_model_delta"] for c in calls)}
        fields = {key: [c[key] for c in calls] for key in METRICS}
        fields.update({f"{key}_tokens": [c["tokens"][key] for c in calls] for key in measurement.TOKEN_FIELDS})
        for key, entries in fields.items():
            values = [value for value in entries if value is not None]
            usage[key] = {"n": len(values), "sum": round(sum(values), 10) if values else None}
        aggregates[label] = usage
    return {
        "planned_calls": len(public), "complete_order_pairs": len(pairs), "complete_blocks": len(complete),
        "by_condition": breakdown(public), "pair_outcomes": dict(outcomes),
        "by_topic": {g: breakdown([r for r in public if r["group"] == g]) for g in dict.fromkeys(r["group"] for r in public)},
        "by_repeat": {str(n): breakdown([r for r in public if r["repeat"] == n]) for n in (1, 2)},
        "paired_metrics": metrics, "aggregates": aggregates,
    }


def audit():
    fixed = b46.read_json(OUT / "frozen.json")
    assert fixed == fixed_state(fixed["revision"])
    progress = b46.read_json(OUT / "progress.json")
    assert progress["finished"]
    inventory = {item["id"]: item for item in cases()}
    records = progress["records"]
    assert len(records) <= len(fixed["plan"])
    public, seen = [], set()
    timeouts = 0
    for index, job in enumerate(fixed["plan"]):
        if index >= len(records):
            assert progress["stop"] is not None
            public.append({**job, "call": None})
            continue
        attempt = records[index]
        assert all(attempt[key] == job[key] for key in job)
        call = attempt["call"]
        timeouts = timeouts + 1 if call["timed_out"] else 0
        published = public_call(inventory[job["id"]], job, call, seen, timeouts)
        if published["stop"]:
            assert index == len(records) - 1 and published["stop"] == progress["stop"]
        public.append({**job, "call": published})
    preflight = b46.read_json(OUT / "preflight.json")
    preflight.pop("auth_volume")
    initial.dump(HERE / "public-runs.json", public)
    initial.dump(HERE / "summary.json", {
        "locked": fixed, "preflight": preflight, "stop": progress["stop"], "results": summarize(public)})
    verify()


def verify():
    public = b46.read_json(HERE / "public-runs.json")
    summary = b46.read_json(HERE / "summary.json")
    locked = summary["locked"]
    assert locked == fixed_state(locked["revision"])
    inventory = {item["id"]: item for item in cases()}
    seen, ended, start = set(), False, 0
    for expected, row in zip(locked["plan"], public, strict=True):
        assert all(row[k] == expected[k] for k in expected)
        call = row["call"]
        if call is None:
            assert summary["stop"]
            ended = True
            continue
        assert not ended
        assert start <= call["start_offset_seconds"] < MAX_SECONDS
        start = call["start_offset_seconds"]
        item = inventory[row["id"]]
        assert call["prompt_sha256"] == initial.sha(prompt_for(item, row["condition"]))
        assert all(call[k] == v for k, v in measurement.reconcile(call, None).items())
        if call["valid"]:
            assert call["session_sha256"] and call["session_sha256"] not in seen
            assert call["model_check"] == "match" and call["status"] == "ok"
            assert call["init_verified"] and call["num_turns"] == 1 and not call["advertised_tools_or_mcp"]
            assert call["tool_use_count"] == call["permission_denials"] == 0 and not call["stop"]
            assert call["grade"] == grade(item, row["condition"], call["answer"])
        if call["session_sha256"]:
            seen.add(call["session_sha256"])
        if call["stop"]:
            assert call["stop"] == summary["stop"]
            ended = True
    assert summary["results"] == summarize(public)
    result = summary["results"]
    print(json.dumps({"verified_calls": result["aggregates"]["all"]["calls"],
                      "complete_order_pairs": result["complete_order_pairs"], "stop": summary["stop"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "audit", "verify"))
    {"run": run, "audit": audit, "verify": verify}[parser.parse_args().mode]()
