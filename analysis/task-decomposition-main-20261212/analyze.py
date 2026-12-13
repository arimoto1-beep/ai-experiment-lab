"""Build blinded review inputs and reproduce B272 main results without API calls."""

import argparse
from collections import defaultdict
from copy import deepcopy
from decimal import Decimal
import re

from . import prepare, run
from ai_lab.personal_api import token_cost


pilot = prepare.pilot
PRIVATE, OBS = run.PRIVATE, run.OBS
PUBLIC = prepare.HERE / "public-runs.json"
BLIND = PRIVATE / "blind-map.json"


def parent_case(row, cases):
    case = cases[row["topic"]]
    if row.get("source") == "missing":
        case = deepcopy(case)
        case["sources"].pop("holds.json")
    return case


def read_optional(path):
    return pilot.read(path) if path.exists() else None


def observation(folder, trial):
    return read_optional(folder / f"{trial}-observation.json")


def blinded(bundle):
    folder = OBS / "parents"
    mapping, docs = {}, defaultdict(list)
    for row in bundle["parents"]:
        trial = row["id"]
        obs = observation(folder, trial)
        if obs is None:
            continue
        neutral = pilot.digest(f"{trial}:{obs['message_sha256']}".encode())[:10]
        mapping[neutral] = trial
        raw = run.text_block(obs)
        plan = pilot.decoded_plan(raw)
        if isinstance(plan, dict) and isinstance(plan.get("tasks"), list):
            for task in plan["tasks"]:
                if isinstance(task, dict):
                    task.pop("requirement_ids", None)
            body = pilot.pretty(plan)
        else:
            body = re.sub(r'"requirement_ids"\s*:\s*\[[^\]]*\]\s*,?', "", raw)
        topic = row["topic"] + ("-" + row["source"] if "source" in row else "")
        docs[topic].append((neutral, obs["stop_reason"], body))
    for topic, items in docs.items():
        text = "\n\n".join(f"## {neutral} {stop}\n\n{body}" for neutral, stop, body in sorted(items))
        (PRIVATE / f"blind-{topic}.md").write_text(text + "\n", encoding="utf-8")
    BLIND.write_text(pilot.pretty(mapping) + "\n", encoding="utf-8")
    print(f"Blinded packets: {len(mapping)}")


def require(ok, trial, problem):
    if not ok:
        raise ValueError(f"{trial}: {problem}")


def checked_call(folder, row, records):
    trial = row["id"]
    attempt = read_optional(folder / f"{trial}-attempt.json")
    obs = observation(folder, trial)
    saved = read_optional(folder / f"{trial}-check.json")
    records[trial] = (attempt, obs)
    if attempt is None:
        require(obs is None and saved is None, trial, "unlogged_dispatch")
        return {}, obs, saved
    expected = prepare.digest_json(row["messages"])
    require(attempt["messages"] == row["messages"] and attempt["input_sha256"] == expected
            and attempt["max_tokens"] == row["max_output"], trial, "input_mismatch")
    result = {key: value for key, value in attempt.items() if key != "messages"}
    if obs is None:
        require(saved is None, trial, "check_without_observation")
        return result, obs, saved
    usage = obs["usage"]
    price = token_cost("anthropic", run.MODEL, usage["input_tokens"], usage["output_tokens"])
    require(Decimal(obs["usd"]) == price, trial, "cost_mismatch")
    result.update(
        api_equivalent_usd=str(price), usage=usage, stop_reason=obs["stop_reason"],
        attempt_seconds=obs["attempt_seconds"], stream_seconds=obs["wall_seconds"],
        response_model=obs["model"], content_sha256=prepare.digest_json(obs["content"]),
        summary=bool(run.text_block(obs, "thinking").strip()),
    )
    return result, obs, saved


def public_phase(status):
    return {key: value for key, value in (status or {}).items() if not key.startswith("deadline_")}


def inspect(bundle, cases, oracle):
    folder, records = OBS / "parents", {}
    parents, children, parent_obs = {}, {}, {}
    parent_ratings = read_optional(run.SEMANTIC) or {}
    child_ratings = read_optional(PRIVATE / "child-ratings.json") or {}
    trace_ratings = read_optional(PRIVATE / "trace-ratings.json") or {}
    summary_ratings = read_optional(PRIVATE / "summary-ratings.json") or {}
    for row in bundle["parents"]:
        trial, case = row["id"], parent_case(row, cases)
        cost, obs, saved = checked_call(folder, row, records)
        result = {k: v for k, v in row.items() if k != "messages"}
        result.update(cost)
        if saved is not None:
            require(saved == run.classify_parent(row, obs, case), trial, "parent_check_mismatch")
            result["machine"] = saved
        if trial in parent_ratings:
            rating = parent_ratings[trial]
            require(set(rating["requirements"]) == set(case["requirements"]), trial, "rubric_mismatch")
            result["rating"] = rating
        if trial in trace_ratings:
            result["trace_rating"] = trace_ratings[trial]
        if trial in summary_ratings:
            result["summary_rating"] = summary_ratings[trial]
        parents[trial] = result
        parent_obs[trial] = obs
    folder = OBS / "children"
    if folder.exists() and (preflight := read_optional(folder / "phase-preflight.json")):
        require(preflight["parent_grades_sha256"] == prepare.digest_json(parent_ratings),
                "children", "parent_grade_changed_after_execution")
    for slot in bundle["child_slots"] + bundle["fixed_children"]:
        trial = slot["id"]
        result = {k: v for k, v in slot.items() if k != "messages"}
        if trial in child_ratings:
            result["rating"] = child_ratings[trial]
        output, topic, row = "roomable.json", "X", slot
        if "parent" in slot:
            parent = parents[slot["parent"]]
            topic, output = parent["topic"], slot["output"]
            route = read_optional(folder / f"{trial}-route.json")
            result["condition"] = parent["condition"]
            if route is None:
                children[trial] = result
                continue
            expected, message = run.anchor_packet(slot, parent, parent_obs[slot["parent"]], cases[topic], oracle[topic])
            require(route == expected, trial, "route_mismatch")
            result["route"] = route
            if message is None:
                require(observation(folder, trial) is None, trial, "unexpected_child_observation")
                children[trial] = result
                continue
            row = {**slot, "messages": message}
        call, obs, saved = checked_call(folder, row, records)
        result.update(call)
        if saved is not None:
            require(saved == run.evaluate_child(obs, output, oracle[topic]), trial, "child_check_mismatch")
            result["machine"] = {key: val for key, val in saved.items() if key != "detail"}
        children[trial] = result
    recorded = {path.name.removesuffix("-attempt.json") for path in OBS.glob("*/*-attempt.json")}
    require(recorded == {trial for trial, (attempt, _) in records.items() if attempt}, "run", "untracked_attempt")
    return parents, children, records


def metrics(rows):
    rows = list(rows)
    observed = [row for row in rows if "usage" in row]
    output = sum(row["usage"]["output_tokens"] for row in observed)
    thinking = [row["usage"].get("output_tokens_details", {}).get("thinking_tokens") for row in observed]
    amount = sum((Decimal(row["api_equivalent_usd"]) for row in observed), Decimal(0))
    completed = sum(bool(row.get("rating", {}).get("complete")) for row in rows)
    accepted = sum(row.get("rating", {}).get("operational") == "PASS" for row in rows)
    passes = [state for row in rows if row.get("rating", {}).get("complete")
              for state in row["rating"]["requirements"].values()]
    return {
        "planned": len(rows), "dispatched": sum("dispatch_jst" in row for row in rows),
        "observed": len(observed), "output_cap": sum(row["stop_reason"] == "max_tokens" for row in observed),
        "summaries": sum(row["summary"] for row in observed), "complete_plans": completed, "accepted_plans": accepted,
        "substantive_pass": passes.count("PASS"), "substantive_required_complete": len(passes),
        "child_success": sum(row.get("rating", {}).get("verdict") == "PASS" for row in rows),
        "child_correct_hold": sum(row.get("rating", {}).get("verdict") == "CORRECT_HOLD" for row in rows),
        "input_tokens": sum(row["usage"]["input_tokens"] for row in observed),
        "output_including_thinking": output,
        "thinking_tokens": sum(thinking) if all(type(x) is int for x in thinking) else None,
        "attempt_seconds": round(sum(row["attempt_seconds"] for row in observed), 3),
        "stream_seconds": round(sum(row["stream_seconds"] for row in observed), 3),
        "api_equivalent_usd": str(amount),
        "usd_per_complete_plan": unit_cost(amount, completed),
        "usd_per_accepted_plan": unit_cost(amount, accepted),
        "usd_per_successful_child": unit_cost(
            amount, sum(row.get("rating", {}).get("verdict") == "PASS" for row in rows)
        ),
    }


def unit_cost(amount, count):
    return str((amount / count).quantize(Decimal("0.0000001"))) if count else None


def paired(parents):
    by_case = {(row["topic"], row["repeat"], row["condition"] + ("4" if row["max_output"] == 4096 else "8")): row
               for row in parents.values() if row["topic"] in ("P", "S")}
    comparisons = (("C4", "C8"), ("B4", "C4"), ("B8", "C8"), ("C4", "D4"), ("C8", "D8"), ("A8", "B8"))
    result = {}
    for left, right in comparisons:
        rows = []
        for topic, rep in prepare.BLOCKS:
            first = by_case.get((topic, rep, left))
            second = by_case.get((topic, rep, right))
            if not first or not second:
                continue
            both = all(row.get("rating", {}).get("complete") for row in (first, second))
            row = {"trials": [first["id"], second["id"]], "both_complete": both,
                   "stop_reasons": [first.get("stop_reason"), second.get("stop_reason")]}
            if all("usage" in x for x in (first, second)):
                row["output_deltas_right_minus_left"] = second["usage"]["output_tokens"] - first["usage"]["output_tokens"]
            if both:
                row["substantive_pass"] = [list(x["rating"]["requirements"].values()).count("PASS")
                                          for x in (first, second)]
            rows.append(row)
        result[f"{left}-{right}"] = rows
    return result


def fallback_replay(parents):
    results = {}
    for condition in ("B", "C"):
        rows = []
        for topic, repeat in prepare.BLOCKS:
            low = parents[f"{topic}{repeat}-{condition}4"]
            high = parents[f"{topic}{repeat}-{condition}8"]
            use_high = low.get("stop_reason") == "max_tokens"
            if "api_equivalent_usd" not in low or "api_equivalent_usd" not in high:
                continue
            ending = high if use_high else low
            cost = Decimal(low["api_equivalent_usd"]) + (Decimal(high["api_equivalent_usd"]) if use_high else 0)
            rows.append({"first": low["id"], "fallback": high["id"] if use_high else None,
                         "complete": ending.get("rating", {}).get("complete"),
                         "accepted": ending.get("rating", {}).get("operational") == "PASS",
                         "estimated_usd": str(cost), "high_only_usd": high["api_equivalent_usd"]})
        results[condition] = rows
    return results


def materialized(records):
    result = {}
    lines = ["# #31 本番の試行別原記録（手元用）", ""]
    for trial, (attempt, obs) in records.items():
        if attempt is None:
            continue
        lines.extend((f"## {trial}", "", "### 実入力", "", attempt["messages"][0]["content"], ""))
        if obs:
            answer = run.text_block(obs)
            lines.extend(("### 推論要約", "", run.text_block(obs, "thinking") or "未取得", "",
                          "### 最終回答", "", answer or "未取得", ""))
            if "child" not in trial:
                plan = pilot.decoded_plan(answer) if obs["stop_reason"] == "end_turn" else None
                suffix = "plan.json" if isinstance(plan, dict) else "answer.txt"
                rendered = pilot.pretty(plan) if isinstance(plan, dict) else answer
                result[PRIVATE / "artifacts" / trial / suffix] = rendered + "\n"
            if obs["stop_reason"] == "end_turn" and "child" in trial:
                decoded = pilot.decoded_plan(answer)
                outputs = decoded.get("outputs") if isinstance(decoded, dict) else None
                if isinstance(outputs, dict):
                    for name, value in outputs.items():
                        if run.check.NAME.fullmatch(name):
                            result[PRIVATE / "artifacts" / trial / name] = pilot.pretty(value) + "\n"
    result[PRIVATE / "all-trials.md"] = "\n".join(lines)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("blind", "collect", "verify"))
    action = parser.parse_args().action
    bundle = run.frozen()
    if action == "blind":
        blinded(bundle)
        return
    cases, oracle = run.catalogs()
    parents, children, records = inspect(bundle, cases, oracle)
    groups = defaultdict(list)
    for row in parents.values():
        group = (f"X-{row['condition']}-{row['source']}" if row["topic"] == "X"
                 else row["condition"] + ("4" if row["max_output"] == 4096 else "8"))
        groups[group].append(row)
    status = {part: read_optional(OBS / f"{part}.json") for part in ("parents", "children")}
    total = metrics([*parents.values(), *children.values()])
    final = status["children"] or status["parents"]
    if final:
        require(final["calls"] == total["dispatched"], "run", "dispatch_count_mismatch")
        require(Decimal(final["known_usd"]) == Decimal(total["api_equivalent_usd"]), "run", "total_cost_mismatch")
    data = {
        "preregistration": "2588e501d1318e1319c0926e596f43602fea04cc",
        "status": {name: public_phase(value) for name, value in status.items()},
        "parents": parents, "children": children, "totals": total,
        "parent_totals": metrics(parents.values()), "child_totals": metrics(children.values()),
        "parent_groups": {group: metrics(rows) for group, rows in groups.items()},
        "child_groups": {condition or "fixed": metrics(row for row in children.values()
                                                       if row.get("condition") == condition)
                         for condition in ("B", "C", "D", None)},
        "matched_parents": paired(parents), "fallback_replay": fallback_replay(parents),
    }
    files = {PUBLIC: pilot.pretty(data) + "\n", **materialized(records)}
    for path, content in files.items():
        if action == "verify":
            require(path.read_text(encoding="utf-8") == content, path.name, "regeneration_mismatch")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
    print(pilot.pretty({"totals": total, "parent_groups": data["parent_groups"]}))


if __name__ == "__main__":
    main()
