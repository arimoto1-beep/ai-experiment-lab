"""Build #32's public release from retained observations without network access."""

import ast
from collections import defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import shutil


HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results"
MAIN = {
    "route": ("claude-thinking-route-20261212", "stage2-trials.csv", 30),
    "system": ("claude-system-prompt-20261212", "trials.csv", 40),
    "length-content": ("claude-system-length-20261213", "trials.csv", 80),
    "context": ("claude-context-length-20261213", "trials.csv", 300),
    "adaptive": ("claude-adaptive-rate-20261213", "trials.csv", 680),
}


def read(directory, name):
    return json.loads((RESULTS / directory / name).read_text(encoding="utf-8-sig"))


def ledger(directory, name):
    return [json.loads(line) for line in (RESULTS / directory / name).read_text(encoding="utf-8-sig").splitlines()]


def table(directory, name):
    with (RESULTS / directory / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write(name, obj):
    (HERE / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()


def trial(group, n, row, auth="api-metered", client="Messages API"):
    return {"trial_id": f"{group}-{n:04}", "study": group, "cohort": "main" if group in MAIN else "technical",
            "authorization": auth, "client": client,
            "model": row.get("model") or "claude-haiku-5-5", "effort": row.get("effort") or ("high" if group == "cli-high" else "medium"),
            "stage": row.get("stage"), "block": row.get("block", row.get("pair")), "position": row.get("position"),
            "condition": row.get("condition"), "task": row.get("task"), "difficulty": row.get("difficulty"),
            "started_jst": row.get("started_jst"), "finished_jst": row.get("finished_jst", row.get("completed_jst")),
            "payload_sha256": row.get("payload_sha256"), "input": row.get("ordinary_input", row.get("input_tokens")),
            "cache_read": row.get("cache_read"), "cache_write": row.get("cache_write"), "output": row.get("output", row.get("output_tokens")),
            "thinking": row.get("thinking", row.get("thinking_tokens")), "summary_chars": row.get("summary_chars", row.get("partial_chars")),
            "thinking_blocks": row.get("thinking_blocks", row.get("reasoning_blocks", row.get("completed_blocks"))),
            "partial_summary": row.get("partial_present"), "completed_summary": row.get("completed_present"), "session_summary": row.get("jsonl_present"),
            "seconds": row.get("seconds"), "api_equivalent_usd": row.get("usd", row.get("api_equivalent_usd")), "stop": row.get("stop"),
            "correct": row.get("correct"), "grade_status": row.get("grade_status"), "parsed_answer": row.get("parsed_answer"),
            **{key: row.get(key) for key in ("both_candidates", "outdoor_unknown", "unsupported_closure", "interim_notice", "hold_notice")}}


def usage_fields(u):
    return {"input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
            "cache_read": u.get("cache_read_input_tokens"), "cache_write": u.get("cache_creation_input_tokens"),
            "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens")}


def references():
    d = "reasoning_summary_probe_20261208"
    p = read(d, "cli-partial/plan.json")
    r = read(d, "cli-partial/observation.json")
    assert r["model_calls_attempted"] == 1
    u = r["usage"]
    yield trial("cli-initial", 1, {"input_tokens": u["input"], "output_tokens": u["output"], "cache_read": u["cache_read"],
        "cache_write": u["cache_write"], "condition": "A", "started_jst": p["started_jst"],
        "thinking_tokens": r["thinking_tokens"], "summary_chars": r["delta_character_counts"]["thinking_delta"],
        "thinking_blocks": r["assistant_block_types"].get("thinking", 0), "seconds": r["wall_seconds"],
        "api_equivalent_usd": r["api_equivalent_usd"], "stop": next(row["stop_reason"] for row in ledger(d, "cli-partial/stream.jsonl") if row.get("type") == "result")}, "plan", "Claude Code")
    d = "personal_api_summary_probe_20261208"
    for path in ("live", "live-anthropic"):
        assert read(d, f"{path}/run.json")["model_attempts"] == 0
    total = read(d, "live-anthropic-reregistered/run.json")
    assert total["model_attempts"] == total["completed_observations"] == 2
    for i, model in enumerate(("claude-haiku-5-5", "claude-opus-5-5"), 1):
        base = f"live-anthropic-reregistered/{model}"
        r = read(d, f"{base}-observation.json")
        t = read(d, f"{base}-attempt.json")
        yield trial("api-summary-pilot", i, usage_fields(r["usage"]) | {"model": model, "condition": "D" if i == 1 else "Opus",
            "started_jst": t.get("started_jst"), "summary_chars": sum(len(x["content"]) for x in r["content"] if x["type"] == "thinking"),
            "thinking_blocks": r["thinking_blocks"], "seconds": r["wall_seconds"], "api_equivalent_usd": r["estimated_usd"], "stop": r["stop_reason"]})
    d = "claude-summary-recheck-20261212"
    for file, auth in (("subscription.jsonl", "plan"), ("api-key-condition.jsonl", "api-metered")):
        started = None
        for r in ledger(d, file):
            if "attempt" in r:
                started = r.get("started_jst")
            if "case" in r:
                yield trial("cli-summary-recheck", ord(r["case"])-64, usage_fields(r["result"]["usage"]) |
                    {"condition": r["case"], "summary_chars": r["nonempty_thinking_delta_chars"], "started_jst": started,
                     "seconds": r["seconds"], "api_equivalent_usd": r["api_equivalent_usd"],
                     "stop": r["result"]["stop_reason"]}, auth, "Claude Code")
    for i, (d, auth) in enumerate((("claude-summary-d-replay-20261212", "plan"), ("claude-summary-d-api-key-20261212", "api-metered")), 1):
        init, r = ledger(d, "live.jsonl")
        assert init["attempted"] == 1
        result = r["result"]
        yield trial("cli-d-replay", i, usage_fields(result["usage"]) | {"condition": "plan" if i == 1 else "key",
            "started_jst": init["started_jst"], "summary_chars": len(r["partial_thinking"]),
            "thinking_blocks": sum(x["type"] == "thinking" for x in r["completed"]),
            "seconds": r["seconds"], "stop": result["stop_reason"],
            "api_equivalent_usd": format(result["total_cost_usd"], ".9f")}, auth, "Claude Code")
    for r in table("claude-high-summary-20261213", "trials.csv"):
        yield trial("cli-high", int(r["number"]), r, "plan", "Claude Code")


def public_prompts():
    text = {}
    def ref(s):
        key = sha256(s.encode()).hexdigest()
        text[key] = s
        return key

    def sanitized(body, retain_system):
        values = {k: body[k] for k in ("model", "max_tokens", "stream", "thinking", "output_config", "service_tier") if k in body}
        values["messages"] = [{"role": m["role"], "text_sha256": ref(m["content"])} for m in body["messages"]]
        if "system" in body:
            blocks = body["system"]
            values["system"] = [{"text_sha256": ref(b["text"])} if retain_system else
                                {"withheld_sha256": sha256(b["text"].encode()).hexdigest(), "characters": len(b["text"])} for b in blocks]
        values["body_sha256"] = digest(body)
        return values

    specs = {}
    design_files = [(name, d, "design.json") for name, (d, _, _) in MAIN.items() if name not in ("route", "adaptive")]
    design_files += [(f"adaptive-{i}", MAIN["adaptive"][0], f"plan-stage{i}.json") for i in (1, 2, 3)]
    for name, directory, file in design_files:
        raw = read(directory, file)
        specs[name] = {"orders": raw.get("orders", raw.get("pair_orders")), "seed": raw.get("seed"),
            "api_version": raw.get("api_version", "2026-10-21"),
            "conditions": {arm:sanitized(body, not ((name == "system" and arm == "B") or
                           (name == "length-content" and arm in ("B", "D")))) for arm, body in raw["payloads"].items()},
            "count_estimates": raw.get("estimated_input_tokens", raw.get("input_counts", raw.get("count_tokens_estimates")))}
    d = "claude-summary-recheck-20261212"
    fixture = ast.parse((RESULTS / d / "live_cli.py").read_text(encoding="utf-8"))
    short = next(ast.literal_eval(n.value) for n in fixture.body if isinstance(n, ast.Assign)
                 and any(isinstance(target, ast.Name) and target.id == "prompt" for target in n.targets))
    full = read("reasoning_summary_probe_20261208", "cli-partial/plan.json")["prompt"]
    mitsuba = read("claude-summary-d-replay-20261212", "input.json")["messages"]
    tasks = read(MAIN["adaptive"][0], "tasks-and-answers.json")
    write("prompts.json", {"text_by_sha256": text | {ref(full):full, ref(short):short}, "plans": specs,
        "technical_prompts": {"cli-initial": ref(full), "cli-summary-recheck": ref(short), "mitsuba": mitsuba},
        "fixed_tasks_and_keys": tasks})


def main():
    rows = []
    for name, (directory, file, count) in MAIN.items():
        source = table(directory, file)
        assert len(source) == count and all(row.get("usd") and not row.get("error") for row in source)
        for number, row in enumerate(source, 1):
            arm = row["condition"]
            rows.append(trial(name, number, row, "plan" if name == "route" and arm == "C" else "api-metered",
                              "Claude Code" if name == "route" and arm in "BC" else "Messages API"))
    rows.extend(references())
    assert len(rows) == 1142 and len({r["trial_id"] for r in rows}) == len(rows)
    with (HERE / "trials.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    groups = defaultdict(list)
    for row in rows:
        for key in (row["study"], row["cohort"], row["cohort"]+"/"+row["authorization"], row["authorization"], "total"):
            groups[key].append(row)
    totals = {key: {"n":len(values), "api_equivalent_usd":str(sum(Decimal(str(r["api_equivalent_usd"])) for r in values)),
                   "sum_trial_seconds":round(sum(float(r["seconds"]) for r in values),3)} for key,values in groups.items()}
    comparisons = {}
    for name, (directory, _, _) in MAIN.items():
        raw = read(directory, "stage2-statistics.json" if name == "route" else "statistics.json")
        if name == "adaptive":
            comparisons[name] = {phase: {field: data[field] for field in ("attempts", "valid", "spend_usd", "groups", "statistics")}
                                 for phase, data in raw["stages"].items()}
        else:
            keep = ("distributions", "correlation", "summary", "comparison", "condition_statistics", "contrasts", "cost_totals", "answer_counts",
                    "thinking_by_pair", "thinking_by_block", "reference_prior_routes", "stop_reasons")
            comparisons[name] = {k:raw[k] for k in keep if k in raw}
    write("aggregates.json", {"totals": totals, "comparisons": comparisons})
    public_prompts()
    figures = HERE / "figures"
    figures.mkdir(exist_ok=True)
    for name, (directory, _, _) in MAIN.items():
        for path in sorted((RESULTS / directory).glob("*.png")):
            shutil.copyfile(path, figures / f"{name}-{path.name}")
    paths = [HERE / name for name in ("trials.csv", "prompts.json", "aggregates.json")] + sorted(figures.glob("*.png"))
    write("manifest.json", {"files": {p.relative_to(HERE).as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths}})
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
