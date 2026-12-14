"""Create shareable, allowlisted data from private run records."""

from collections import Counter
import csv
from statistics import median

from . import diagnostics, policy, run, scoring, tasks


METHODS = ("always_direct", "always_split", "fixed", "judge", "plan", "failure_replay")
STEPS = ("direct", "child1", "child2", "merge", "judge", "plan")


def trial(folder, case, rep, step):
    prefix = folder / f"{case.id}-{rep}-{step}"

    def read_part(suffix):
        path = prefix.with_name(prefix.name + suffix)
        return run.read(path) if path.exists() else None

    dispatch, response, score = (read_part(suffix) for suffix in ("-dispatch.json", "-response.json", "-score.json"))
    row = {"case": case.id, "repeat": rep, "step": step, "dispatched": dispatch is not None}
    if response is None:
        return row
    obs = response["observation"]
    usage = obs["usage"]
    input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
    row.update({
        "stop_reason": obs["stop_reason"], "input_tokens": input_tokens, "output_tokens": output_tokens,
        "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
        "summary_has_text": bool(run.body(obs, "thinking").strip()),
        "input_sha256": dispatch["messages_sha256"],
        "output_sha256": run.digest(run.body(obs, "text")),
        "sent_jst": dispatch["sent_jst"], "received_jst": response["received_jst"],
        "request_seconds": response["request_seconds"], "api_seconds": obs["wall_seconds"],
    })
    if score is not None:
        result = score["score"]
        if step in ("judge", "plan"):
            row.update({key: result[key] for key in ("format", "label")})
        else:
            row.update({key: result[key] for key in ("formal", "format", "content", "supplement_pass",
                                                    "gate", "gate_issues", "normalization")})
            row["different_rows"] = len(result["different_rows"])
            row["gate_seconds"] = result["gate_ns"] / 1e9
        row["usd"] = float(score["cost_usd"])
    return row


def job(folder, case_id, rep, step):
    path = folder / f"{case_id}-{rep}-{step}-job.json"
    return run.read(path)["seconds"] if path.exists() else None


def route(folder, case, rep, rows, name):
    stages = ("direct",) if name == "direct" else ("child1", "child2", "merge")
    records = [rows[stage] for stage in stages]
    terminal = records[-1]
    if not all("usd" in row for row in records):
        return None
    result = {"case": case.id, "difficulty": case.difficulty, "layout": case.layout, "repeat": rep, "route": name,
              "usd": sum(row["usd"] for row in records),
              "seconds": job(folder, case.id, rep, stages[0]),
              "gate_seconds": sum(row["gate_seconds"] for row in records)}
    result.update({key: terminal[key] for key in ("formal", "format", "content", "gate", "supplement_pass")})
    return result


def replay(method, match, folder, case, rep, choices):
    direct, split = match["direct"], match["split"]
    tag, judge = None, None
    if method == "failure_replay":
        selected = policy.failure_replay(direct["gate"])
    elif method == "always_direct":
        selected = ("direct",)
    elif method == "always_split":
        selected = ("split",)
    else:
        judge = choices.get(method)
        tag = tasks.fixed(case) if method == "fixed" else judge.get("label")
        selected = ({"DIRECT": "direct", "DECOMPOSE": "split"}.get(tag),)
    picked = match.get(selected[-1])
    used = [match[name] for name in selected if name]
    price = sum(item["usd"] for item in used) + (judge["usd"] if judge else 0)
    elapsed = sum(item["seconds"] for item in used)
    if judge:
        elapsed += job(folder, case.id, rep, method)
    recovered = selected == ("direct", "split") and not direct["formal"] and split["formal"]
    return {"method": method, "case": case.id, "repeat": rep, "choice": tag,
            "routes": [name for name in selected if name], "formal": bool(picked and picked["formal"]),
            "held_or_invalid_choice": picked is None, "usd": price, "seconds": elapsed,
            "gate_seconds": sum(item["gate_seconds"] for item in used),
            "decision_usd": judge["usd"] if judge else 0, "recovered": recovered,
            "split_used": "split" in selected}


def timing(rows):
    return round(sum(row["seconds"] for row in rows), 9)


def phase(name):
    folder = run.PRIVATE / name
    phase_file = folder / "phase.json"
    if not phase_file.exists():
        return None
    result = run.read(phase_file)
    batch, routes, replays = [], [], []
    for case, rep, jobs in tasks.schedule(name):
        planned = {step for job in jobs for step in job}
        rows = {step: trial(folder, case, rep, step) for step in STEPS if step in planned}
        expected = scoring.reference(case)
        for step in ("direct", "child1", "child2", "merge"):
            if step in rows and (diagnostic := diagnostics.diagnostic(folder, case, rep, step, expected)):
                rows[step]["exploratory_row_marker_check"] = diagnostic
        batch.extend(rows.values())
        match = {method: route(folder, case, rep, rows, method) for method in ("direct", "split")}
        routes.extend(row for row in match.values() if row)
        if all(match.values()):
            eligible = set(METHODS) if (name == "main" or rep == 1) else set()
            for method in METHODS:
                if method not in eligible or (method in ("judge", "plan") and "usd" not in rows[method]):
                    continue
                replays.append(replay(method, match, folder, case, rep, rows))
    references = []
    for case in tasks.cases(name):
        direct = [row for row in routes if row["case"] == case.id and row["route"] == "direct"]
        split = [row for row in routes if row["case"] == case.id and row["route"] == "split"]
        group, label = policy.route_reference(direct, split, 2 if name == "pilot" else 3)
        references.append({"case": case.id, "difficulty": case.difficulty, "layout": case.layout,
                           "group": group, "label": label, "direct_pass": sum(row["formal"] for row in direct),
                           "split_pass": sum(row["formal"] for row in split),
                           "direct_n": len(direct), "split_n": len(split)})
    return {"result": result, "environment": run.read(folder / "started.json"), "calls": batch,
            "routes": routes, "replays": replays, "references": references}


def summarize(data):
    groups = {}
    labels = {row["case"]: row for row in data["references"]}
    for method in METHODS:
        rows = [row for row in data["replays"] if row["method"] == method]
        finished, usd = sum(row["formal"] for row in rows), sum(row["usd"] for row in rows)
        split_used = sum(row["split_used"] for row in rows)
        actionable = [row for row in rows if labels[row["case"]]["label"] and row["choice"]]
        raw_choices = [row for row in rows if row["choice"] is not None]
        method_calls = [row for row in data["calls"] if row["step"] == method and "usd" in row]
        by_case = [labels[row["case"]] for row in rows]
        groups[method] = {
            "n": len(rows), "passed": finished, "usd": usd, "usd_per_pass": usd / finished if finished else None,
            "elapsed_seconds": timing(rows),
            "gate_seconds": sum(row["gate_seconds"] for row in rows),
            "decision_usd": sum(row["decision_usd"] for row in rows),
            "decision_seconds": sum(row["request_seconds"] for row in method_calls),
            "split_used": split_used, "recovered": sum(row["recovered"] for row in rows),
            "holds_or_invalid": sum(row["held_or_invalid_choice"] for row in rows),
            "choice_counts": Counter(row["choice"] or "INVALID" for row in rows)
                             if method in ("fixed", "judge", "plan") else {},
            "decidable_case_slots": sum(row["label"] is not None for row in by_case),
            "route_accuracy_n": len(actionable),
            "route_accuracy": sum(row["choice"] == labels[row["case"]]["label"] for row in actionable),
            "missed_needed": sum(row["choice"] == "DIRECT" and labels[row["case"]]["group"] == "decomposition_needed"
                                 for row in raw_choices),
            "unnecessary_split": sum(row["choice"] == "DECOMPOSE" and labels[row["case"]]["group"] == "direct_sufficient"
                                     and labels[row["case"]]["split_pass"] == labels[row["case"]]["split_n"]
                                     for row in raw_choices),
            "sensitivity_usd_per_pass": {str(extra): (usd + extra * split_used) / finished if finished else None
                                         for extra in (0.0008, 0.0023, 0.0031)},
        }
    by_step = {}
    for step in STEPS:
        rows = [row for row in data["calls"] if row["step"] == step and "usd" in row]
        count = lambda key: sum(row.get(key, 0) or 0 for row in rows)
        by_step[step] = {"n": len(rows), "input": count("input_tokens"), "output": count("output_tokens"),
                         "thinking": count("thinking_tokens"), "summary": count("summary_has_text"),
                         "thinking_missing": sum(row["thinking_tokens"] is None for row in rows),
                         "usd": count("usd"), "seconds": count("request_seconds"),
                         "format_pass": count("format"), "formal_pass": count("formal"),
                         "supplement_pass": count("supplement_pass"),
                         "content": Counter(row.get("content") for row in rows if "content" in row),
                         "stop": Counter(row["stop_reason"] for row in rows),
                         "gate": Counter(row.get("gate") for row in rows if "gate" in row),
                         "choice": Counter(row.get("label") or "INVALID" for row in rows if "label" in row)}
    by_route = {}
    for method in ("direct", "split"):
        rows = [row for row in data["routes"] if row["route"] == method]
        counts = Counter((row["gate"], row["formal"]) for row in rows)
        by_route[method] = {"n": len(rows), "passed": sum(row["formal"] for row in rows),
                            "format_pass": sum(row["format"] for row in rows),
                            "content": Counter(row["content"] for row in rows),
                            "supplement_pass": sum(row["supplement_pass"] for row in rows),
                            "median_usd": median(row["usd"] for row in rows) if rows else None,
                            "median_seconds": median(row["seconds"] for row in rows) if rows else None,
                            "gate_confusion": {f"{gate}_{passed}": n for (gate, passed), n in counts.items()}}
    return {"methods": groups, "steps": by_step, "routes": by_route}


def export():
    data = {name: rows for name in run.COUNTS if (rows := phase(name)) is not None}
    for rows in data.values():
        rows["summary"] = summarize(rows)
    run.write(run.HERE / "public-results.json", data)
    for key in ("calls", "routes", "replays", "references"):
        table = [{"phase": name, **row} for name, rows in data.items() for row in rows[key]]
        if not table:
            continue
        fields = list(dict.fromkeys(field for row in table for field in row))
        with (run.HERE / f"{key}.csv").open("x", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(table)
    fields = (
        "phase", "method", "n", "passed", "usd", "usd_per_pass", "elapsed_seconds", "gate_seconds",
        "decision_usd", "decision_seconds", "split_used", "recovered", "holds_or_invalid",
    )
    with (run.HERE / "article-methods.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for name, rows in data.items():
            for method, result in rows["summary"]["methods"].items():
                writer.writerow({"phase": name, "method": method, **result})


if __name__ == "__main__":
    export()
