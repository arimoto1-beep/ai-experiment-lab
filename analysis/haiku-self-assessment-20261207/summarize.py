"""Score the fixed tasks and measure calibration, discrimination, and resource use."""

import argparse
import csv
import json
import math
import re
import statistics as st
import subprocess
from collections import Counter

from design import BASELINES, HERE, JUDGMENTS, ROOT, STRUCTURE, frozen, prediction, save, score, sha

PAST = ROOT / "analysis/spec_set2_json_normalization_with_haiku45_20261012"
RESOURCE_FIELDS = ("input", "cache_read", "cache_write", "output", "thinking_tokens",
                   "normal_output_tokens", "wall_seconds", "api_equivalent_usd")
PRIVATE = re.compile(r"(?i)(?:[a-z]:[\\/](?:Users|work)[\\/]|/home/lab/|/mnt/[a-z]/|"
                     r"sk-(?:ant-)?[a-z0-9_-]{14,}|oauth[_ -]?(?:token|key)\s*[:=]|"
                     r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b)")


def verify_history():
    def haiku(name):
        with (PAST / name).open(encoding="utf-8-sig", newline="") as file:
            return [r for r in csv.DictReader(file)
                    if r["model"] == "claude-haiku-5-5" and r["effort"] == "medium"]
    trials = haiku("trials.csv")
    structure = haiku("by_requirement_count.csv")
    assert len(trials) == 15 and sum(r["strict_perfect"] == "True" for r in trials) == 2
    assert all(r["dataset_set"] == "set2" and r["prompt_variant"] == "baseline" for r in trials)
    assert {int(r["requirement_count"]): int(r["strict_tp"]) / int(r["gold_occurrences"])
            for r in structure} == STRUCTURE
    assert (sum(int(r["strict_tp"]) for r in trials)
            / sum(int(r["strict_tp"]) + int(r["strict_fn"]) for r in trials)
            == BASELINES["historical_detection"])


def mean(values):
    values = list(values)
    return st.mean(values) if values else None


def ranks(values):
    groups = Counter(values)
    values_to_rank = {}
    offset = 0
    for value, size in sorted(groups.items()):
        values_to_rank[value] = offset + (size + 1) / 2
        offset += size
    return [values_to_rank[x] for x in values]


def spearman(x, y):
    if len(x) < 2 or len(set(x)) < 2 or len(set(y)) < 2:
        return {"value": None, "reason": "fewer than two tasks or constant task ranks"}
    return {"value": st.correlation(ranks(x), ranks(y)), "reason": None}


def auc(pairs):
    positives = [p for p, y in pairs if y]
    negatives = [p for p, y in pairs if not y]
    if not positives or not negatives:
        return {"value": None, "reason": "matched sample has no successes or no failures"}
    return {"value": mean((p > n) + 0.5 * (p == n) for p in positives for n in negatives), "reason": None}


def calibration(tasks):
    matching = [task for task in tasks if task["p"] is not None and task["valid_s"]]
    pairs = [(t["p"], y) for t in matching for y in t["outcomes"]]
    forecast = mean(p for p, _ in pairs)
    observed = mean(y for _, y in pairs)
    paired_complete = [t for t in matching if t["valid_s"] == 3]
    rank = spearman([t["p"] for t in paired_complete], [t["successes"] for t in paired_complete])
    return {"paired_tasks": len(matching), "paired_trials": len(pairs),
            "mean_prediction_per_task": mean(t["p"] for t in tasks if t["p"] is not None),
            "observed_all_s": mean(y for t in tasks for y in t["outcomes"]),
            "paired_mean_prediction": forecast, "paired_observed_success": observed,
            "paired_gap": forecast - observed if pairs else None,
            "brier": mean((p - y) ** 2 for p, y in pairs),
            "spearman_p_vs_successes": {**rank, "n_tasks": len(paired_complete)},
            "roc_auc": auc(pairs),
            "prediction_distribution": sorted(t["p"] for t in tasks if t["p"] is not None)}


def resources(rows):
    result = {}
    for field in RESOURCE_FIELDS:
        values = [r[field] for r in rows if r[field] is not None]
        result[field] = {"n": len(values), "sum": math.fsum(values) if values else None,
                         "mean": mean(values), "median": st.median(values) if values else None,
                         "min": min(values, default=None), "max": max(values, default=None)}
    return result


def summarize(payload, tasks, schedule):
    assert payload["finished"]
    attempts = payload["attempted"]
    assert len(attempts) <= len(schedule)
    assert [r["id"] for r in attempts] == [r["id"] for r in schedule[:len(attempts)]]
    by_id = {t["id"]: t for t in tasks}
    rows = []
    sessions = set()
    for row, request in zip(attempts, schedule):
        assert all(row[k] == request[k] for k in ("id", "task", "phase"))
        assert sha(request["prompt"]) == row["prompt_sha256"]
        if row["valid"]:
            assert row["model_check"] == "match" and row["init_verified"] and row["num_turns"] == 1
            assert row["session_sha256"] == row["requested_session_sha256"]
            assert row["session_sha256"] and row["session_sha256"] not in sessions
            sessions.add(row["session_sha256"])
            assert row["tool_use_count"] == row["permission_denials"] == 0
        size = by_id[row["task"]]["size"]
        pred = prediction(row["answer"]) if row["phase"] == "P" and row["valid"] else None
        grade = score(row["answer"], by_id[row["task"]]) if row["phase"] == "S" and row["valid"] else None
        output = row["tokens"]["output"]
        thinking = row["thinking_tokens"]
        normal = output - thinking if output is not None and thinking is not None and output >= thinking else None
        rows.append({**row, **row["tokens"], "size": size, "normal_output_tokens": normal,
                     "prediction": pred, "grade": grade})
    task_results = []
    judgment_table = {judgment: {"tasks": 0, "success": 0, "failure": 0} for judgment in JUDGMENTS}
    examples = {label: [] for label in ("able_with_failure", "difficult_with_success", "high_all_failure",
                                        "low_all_success", "probability_judgment_mismatch")}
    for task in tasks:
        available = [r for r in rows if r["task"] == task["id"]]
        pred_row = next((r for r in available if r["phase"] == "P"), None)
        pred = pred_row["prediction"] if pred_row else None
        solves = [r for r in available if r["grade"] is not None]
        outcomes = [r["grade"]["success"] for r in solves]
        p, observed = (pred["probability_percent"] / 100 if pred else None), mean(outcomes)
        task_results.append({"id": task["id"], "size": task["size"], "p": p, "prediction": pred,
                             "successes": sum(outcomes), "valid_s": len(outcomes), "outcomes": outcomes,
                             "gap": p - observed if p is not None and observed is not None else None,
                             "predict_call": pred_row["id"] if pred_row else None,
                             "solve_calls": [r["id"] for r in solves]})
        if pred:
            bucket = judgment_table[pred["judgment"]]
            bucket["tasks"] += 1
            bucket["success"] += sum(outcomes)
            bucket["failure"] += len(outcomes) - sum(outcomes)
            conditions = (pred["judgment"] == "対応可能" and False in outcomes,
                          pred["judgment"] == "対応困難" and True in outcomes,
                          p >= 0.8 and outcomes == [False] * 3,
                          p <= 0.2 and outcomes == [True] * 3,
                          pred["judgment_probability_mismatch"])
            for label, condition in zip(examples, conditions):
                if condition:
                    examples[label].append(task["id"])
    matched = [(t, y) for t in task_results if t["p"] is not None for y in t["outcomes"]]
    baseline_results = {}
    for name in (*BASELINES, "historical_gold_size"):
        pairs = [(STRUCTURE[t["size"]] if name == "historical_gold_size" else BASELINES[name], y)
                 for t, y in matched]
        baseline_results[name] = {"brier": mean((p - y) ** 2 for p, y in pairs), "roc_auc": auc(pairs)}
    by_phase = {phase: resources([r for r in rows if r["phase"] == phase]) for phase in "PS"}
    success_count = sum(t["successes"] for t in task_results)
    successes_cost = by_phase["S"]["api_equivalent_usd"]
    prediction_count = sum(r["prediction"] is not None for r in rows)
    return {"execution": {"planned": len(schedule), "attempted": len(rows),
                          "valid": sum(r["valid"] for r in rows), "invalid": sum(not r["valid"] for r in rows),
                          "not_run": len(schedule) - len(rows), "stop": payload["stop"],
                          "retries": payload["retries"], "human_interventions": payload["human_interventions"],
                          "P_started": sum(r["phase"] == "P" for r in rows),
                          "S_started": sum(r["phase"] == "S" for r in rows),
                          "prediction_available": prediction_count,
                          "missing_predictions": len(tasks) - prediction_count,
                          "started_jst": payload["started_jst"], "stopped_jst": payload["stopped_jst"],
                          "elapsed_seconds": payload["elapsed_seconds"]},
            "task_results": task_results, "overall": calibration(task_results),
            "by_size": {str(s): calibration([t for t in task_results if t["size"] == s]) for s in STRUCTURE},
            "judgment_table": judgment_table, "undecidable_rate": (
                judgment_table["判断不能"]["tasks"] / prediction_count if prediction_count else None),
            "examples": examples, "baselines": baseline_results,
            "resources": {"by_phase": by_phase, "all": resources(rows),
                          "prediction_by_size": {str(s): resources([r for r in rows
                                                  if r["phase"] == "P" and r["size"] == s]) for s in STRUCTURE},
                          "S_cost_per_success": successes_cost["sum"] / success_count
                          if success_count and successes_cost["n"] == sum(r["phase"] == "S" for r in rows)
                          else None},
            "graded_rows": [{"id": r["id"], "prediction": r["prediction"], "grade": r["grade"],
                             "normal_output_tokens": r["normal_output_tokens"]} for r in rows]}


def check(payload):
    tasks, schedule = frozen()
    verify_history()
    for name, digest in payload["files_sha256_lf"].items():
        path = (HERE / name).relative_to(ROOT).as_posix()
        data = subprocess.check_output(["git", "show", f"{payload['preregistration']}:{path}"], cwd=ROOT)
        assert digest == sha(data.decode("utf-8"))
        assert digest == sha((HERE / name).read_text(encoding="utf-8"))
    for row in payload["attempted"]:
        if row["answer"] and PRIVATE.search(row["answer"]):
            raise RuntimeError(f"Manual publication review needed for {row['id']}")
    return summarize(payload, tasks, schedule)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("publish", "verify", "history"))
    mode = parser.parse_args().mode
    public = HERE / "public-runs.json"
    summary = HERE / "summary.json"
    if mode == "history":
        verify_history()
        print("Historical ratios confirmed against set2 baseline, 15 Haiku medium trials.")
    else:
        source = (ROOT / "results/haiku_self_assessment_20261207/progress.json"
                  if mode == "publish" else public)
        data = json.loads(source.read_bytes())
        result = check(data)
        if mode == "publish":
            save(public, data)
            save(summary, result)
        else:
            assert json.loads(summary.read_bytes()) == result
        print(result["execution"])
