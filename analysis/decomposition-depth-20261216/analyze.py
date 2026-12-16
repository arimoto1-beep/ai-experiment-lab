"""Create shareable, allowlisted tables from private B208 run records (no texts, summaries or keys)."""

from collections import Counter, defaultdict
import csv
from decimal import Decimal
import json
from statistics import mean, median

from . import fixtures, grading, run

LIMITS = (4096, 8192)
ROLES = ("direct", "plan", "leaf", "node_exec", "node_split", "grand_leaf", "node_merge", "merge")


def response(folder, name):
    path = folder / f"{name}-response.json"
    return run.read(path) if path.exists() else None


def call_rows(phase, case, rep, method, folder, job):
    kinds = {node["call"]: node.get("kind") for node in job["nodes"]}
    rows = []
    for call in job["calls"]:
        saved = response(folder, call["name"])
        obs = saved["observation"]
        usage = obs["usage"]
        dispatch = run.read(folder / f"{call['name']}-dispatch.json")
        role = call["role"]
        if role == "node":
            role = "node_split" if kinds.get(call["name"]) == "split" else "node_exec"
        elif role == "leaf" and call["depth"] == 2:
            role = "grand_leaf"
        score = call.get("score") or {}
        out = usage["output_tokens"]
        rows.append({
            "phase": phase, "case": case.id, "layout": case.layout, "repeat": rep, "method": method,
            "call": call["name"], "role": role, "depth": call["depth"],
            "scope": fixtures.Scope(tuple(call["scope"]["desks"]), tuple(call["scope"]["items"]),
                                    call["scope"]["stage"]).label() if call["scope"] else "",
            "stop_reason": obs["stop_reason"], "request_max_tokens": dispatch["request_max_tokens"],
            "input_tokens": usage["input_tokens"], "output_tokens": out,
            "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
            "summary_has_text": bool(run.body(obs, "thinking").strip()),
            "sent_jst": dispatch["sent_jst"], "request_seconds": round(saved["request_seconds"], 3),
            "api_seconds": obs["wall_seconds"], "usd": call["usd"],
            "formal": score.get("formal"), "format": score.get("format"), "content": score.get("content"),
            "supplement_pass": score.get("supplement_pass"), "correct_rows": score.get("correct_rows"),
            "required_rows": score.get("required_rows"), "hold": score.get("hold"),
            "input_sha256": dispatch["messages_sha256"], "output_sha256": run.digest(run.body(obs, "text")),
            **{f"over_{limit}": obs["stop_reason"] == "end_turn" and out > limit for limit in LIMITS},
        })
    return rows


def leaves(job):
    found = []
    for node in job["nodes"]:
        if node.get("kind") == "leaf":
            found.append(node)
        elif node.get("kind") == "split":
            found += node["children"]
    return found


def scope_of(node):
    return fixtures.Scope(tuple(node["scope"]["desks"]), tuple(node["scope"]["items"]), node["scope"]["stage"])


def origins(case, folder, job, answer):
    """Classify each required row by the leaf value and the final value."""
    final_text = run.body(response(folder, "merge")["observation"], "text") if response(folder, "merge") else ""
    final, _ = grading.read(final_text)
    final = final or {}
    counts = Counter()
    cover = {}
    for node in leaves(job):
        text = run.body(response(folder, node["call"])["observation"], "text") if response(folder, node["call"]) else ""
        observed, _ = grading.read(text)
        prompt = run.read(folder / f"{node['call']}-input.json")[0]["content"]
        conditional = grading.allocate(case, grading.received_stock([prompt]))
        counts["leaf_off_scope_rows"] += len(set(observed or {}) - fixtures.keys(case, scope_of(node)))
        for key in fixtures.keys(case, scope_of(node)):
            cover.setdefault(key, ((observed or {}).get(key), conditional.get(key)))
    for key, value in answer.items():
        final_ok = final.get(key) == value
        if key not in cover:
            counts["uncovered_filled" if final_ok else "uncovered_wrong"] += 1
            continue
        leaf_value, conditional = cover[key]
        leaf_ok = leaf_value == value
        if not leaf_ok and leaf_value is None:
            counts["leaf_missing_or_unreadable"] += 1
        elif not leaf_ok and key.startswith("R ") and leaf_value == conditional:
            counts["leaf_wrong_propagated"] += 1
        elif not leaf_ok:
            counts["leaf_wrong_own"] += 1
        counts[{(True, True): "kept_correct", (False, True): "merge_fixed", (True, False): "merge_broke",
                (False, False): "child_error_kept"}[(leaf_ok, final_ok)]] += 1
    return counts


def job_row(phase, case, rep, method, folder, job, calls):
    answer = grading.gold(case)
    final = (job["final"] or {}).get("score") or {}
    row = {"phase": phase, "case": case.id, "layout": case.layout, "repeat": rep, "method": method,
           "status": job["status"], "calls": len(job["calls"]), "usd": job["usd"],
           "seconds": round(job["seconds"], 3), "formal": bool(final.get("formal")),
           "supplement_pass": bool(final.get("supplement_pass")), "gate": final.get("gate"),
           "consistent_but_wrong": bool(final.get("consistent_but_wrong")),
           "correct_rows": final.get("correct_rows", 0), "required_rows": len(answer),
           "final_stop": next((c["stop_reason"] for c in calls if c["role"] in ("direct", "merge")), None),
           "any_max_tokens": any(c["stop_reason"] == "max_tokens" for c in calls),
           "output_tokens": sum(c["output_tokens"] for c in calls),
           "thinking_tokens": sum(c["thinking_tokens"] or 0 for c in calls),
           **{f"over_{limit}": any(c[f"over_{limit}"] for c in calls) for limit in LIMITS}}
    if method == "direct":
        return row
    plan = job["plan"] or {}
    found = leaves(job)
    splits = [node for node in job["nodes"] if node.get("kind") == "split"]
    provided = [{"scope": scope_of(node), "provided": set(node["provided"])} for node in found]
    checks = grading.plan_checks(case, provided) if found else {}
    texts = [run.body(response(folder, node["call"])["observation"], "text") for node in found
             if response(folder, node["call"])]
    mech = grading.mechanical_merge(case, texts, answer) if found else {"pass": False, "reason": "no_leaves"}
    row.update({
        "plan_issues": ";".join(plan.get("issues", [])), "plan_entries": len(plan.get("entries", [])),
        "plan_other_lines": plan.get("other_lines"), "leaves": len(found),
        "max_depth": max((node["depth"] for node in found), default=0),
        "splits": len(splits), "invalid_splits": sum(bool(node["split"]["issues"]) for node in splits),
        "missing_keys": checks.get("missing_keys"), "overlap_keys": checks.get("overlap_keys"),
        "shared_pool_split": checks.get("shared_pool_split"), "dependency_missing": checks.get("dependency_missing"),
        "plan_valid": checks.get("valid"), "mechanical_pass": mech["pass"], "mechanical_reason": mech["reason"],
        "leaf_formal": sum(1 for c in calls if c["role"] in ("leaf", "node_exec", "grand_leaf") and c["formal"]),
        "leaf_total": sum(1 for c in calls if c["role"] in ("leaf", "node_exec", "grand_leaf")),
        "leaf_scopes": " | ".join(scope_of(node).label() for node in found),
    })
    if found and response(folder, "merge"):
        row.update(origins(case, folder, job, answer))
    return row


def collect(phase, private=run.PRIVATE):
    folder = private / phase
    calls, jobs = [], []
    for case, rep, method in fixtures.schedule(phase):
        job_dir = folder / f"{case.id}-{rep}-{method}"
        if not (job_dir / "job.json").exists():
            continue
        job = run.read(job_dir / "job.json")
        rows = call_rows(phase, case, rep, method, job_dir, job)
        calls += rows
        jobs.append(job_row(phase, case, rep, method, job_dir, job, rows))
    return calls, jobs


def until_pass(jobs, method):
    """Replay the fixed repeat order as retries: cost and time until the first formal pass, per task."""
    result = {}
    for case in sorted({job["case"] for job in jobs}):
        spent, seconds, reached = Decimal("0"), 0.0, None
        for job in sorted((j for j in jobs if j["case"] == case and j["method"] == method), key=lambda j: j["repeat"]):
            spent += Decimal(job["usd"])
            seconds += job["seconds"]
            if job["formal"]:
                reached = job["repeat"]
                break
        result[case] = {"attempts_to_pass": reached, "usd": str(spent), "seconds": round(seconds, 1)}
    return result


def summary(calls, jobs):
    methods = {}
    for method in fixtures.METHODS:
        rows = [job for job in jobs if job["method"] == method]
        if not rows:
            continue
        passed = sum(job["formal"] for job in rows)
        usd = sum(Decimal(job["usd"]) for job in rows)
        mine = [c for c in calls if c["method"] == method]
        stages = defaultdict(lambda: {"calls": 0, "usd": Decimal("0"), "output_tokens": 0})
        for c in mine:
            stages[c["role"]]["calls"] += 1
            stages[c["role"]]["usd"] += Decimal(c["usd"])
            stages[c["role"]]["output_tokens"] += c["output_tokens"]
        methods[method] = {
            "jobs": len(rows), "formal": passed, "supplement": sum(j["supplement_pass"] for j in rows),
            "row_accuracy": round(mean(j["correct_rows"] / j["required_rows"] for j in rows), 4),
            "consistent_but_wrong": sum(j["consistent_but_wrong"] for j in rows),
            "max_tokens_jobs": sum(j["any_max_tokens"] for j in rows),
            "usd": str(usd), "usd_per_pass": str(round(usd / passed, 7)) if passed else None,
            "seconds_total": round(sum(j["seconds"] for j in rows), 1),
            "seconds_median": round(median(j["seconds"] for j in rows), 1),
            "calls": len(mine), "output_tokens": sum(c["output_tokens"] for c in mine),
            "thinking_tokens": sum(c["thinking_tokens"] or 0 for c in mine),
            "stages": {role: {**value, "usd": str(value["usd"])} for role, value in stages.items()},
            "until_pass": until_pass(jobs, method),
            "per_case": {case: sum(j["formal"] for j in rows if j["case"] == case)
                         for case in sorted({j["case"] for j in rows})},
            "caps": {str(limit): {"calls_over": sum(c[f"over_{limit}"] for c in mine),
                                  "passed_jobs_with_call_over": sum(j["formal"] and j[f"over_{limit}"] for j in rows)}
                     for limit in LIMITS},
        }
    return {
        "calls": len(calls), "jobs": len(jobs),
        "usd": str(sum(Decimal(c["usd"]) for c in calls)),
        "input_tokens": sum(c["input_tokens"] for c in calls),
        "output_tokens": sum(c["output_tokens"] for c in calls),
        "thinking_tokens": sum(c["thinking_tokens"] or 0 for c in calls),
        "thinking_missing": sum(c["thinking_tokens"] is None for c in calls),
        "summary_text": sum(c["summary_has_text"] for c in calls),
        "max_tokens_stops": sum(c["stop_reason"] == "max_tokens" for c in calls),
        "request_cap_values": sorted({c["request_max_tokens"] for c in calls}),
        "max_output_tokens": max((c["output_tokens"] for c in calls), default=0),
        "max_request_seconds": max((c["request_seconds"] for c in calls), default=0),
        "methods": methods,
    }


def write_csv(path, rows):
    fields = []
    for row in rows:
        fields += [key for key in row if key not in fields]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    data, all_calls, all_jobs = {}, [], []
    for phase in ("pilot", "main"):
        if not (run.PRIVATE / phase / "phase.json").exists():
            continue
        calls, jobs = collect(phase)
        record = run.read(run.PRIVATE / phase / "phase.json")
        data[phase] = {"phase_record": {k: record[k] for k in ("ended_jst", "wall_seconds", "stop", "estimated_usd")}
                       | {"jobs": len(record["jobs"])}, "summary": summary(calls, jobs)}
        all_calls += calls
        all_jobs += jobs
    write_csv(run.HERE / "calls.csv", all_calls)
    write_csv(run.HERE / "jobs.csv", all_jobs)
    (run.HERE / "public-results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8", newline="\n")
    print(json.dumps({p: {m: {k: v[k] for k in ("formal", "jobs", "usd", "usd_per_pass", "row_accuracy")}
                          for m, v in d["summary"]["methods"].items()} for p, d in data.items()},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
