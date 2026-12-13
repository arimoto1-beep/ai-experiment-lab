"""Recheck recorded B272 trials offline and prepare audited, shareable data."""

import argparse
from collections import Counter
from decimal import Decimal

from . import check, run
from ai_lab.personal_api import token_cost


HERE = run.HERE
PRIVATE = run.PRIVATE
OBS = PRIVATE / "observations"
RATINGS = HERE / "ratings.json"
PUBLIC = HERE / "public-runs.json"


def block_text(observation, kind):
    return "\n".join(block["content"] for block in observation["content"] if block["type"] == kind)


def load_call(trial, expected_messages):
    attempt_file = OBS / f"{trial}-attempt.json"
    observation_file = OBS / f"{trial}-observation.json"
    if not attempt_file.exists():
        require(not observation_file.exists(), trial, "observation_without_dispatch")
        return {}, None, None
    attempt = run.read(attempt_file)
    input_hash = run.digest(run.pretty(expected_messages).encode("utf-8"))
    require(attempt["messages"] == expected_messages and attempt["sha256"] == input_hash,
            trial, "input_mismatch")
    require(attempt["id"] == trial, trial, "dispatch_id_mismatch")
    row = {"input_sha256": input_hash, "input_count_estimate": attempt["input_estimate"],
           "dispatch_jst": attempt["dispatch_jst"], "reservation_usd": attempt["reserve_usd"]}
    if not observation_file.exists():
        return row, attempt, None
    observation = run.read(observation_file)
    usage = observation["usage"]
    cost = token_cost("anthropic", run.MODEL, usage["input_tokens"], usage["output_tokens"])
    require(Decimal(observation["usd"]) == cost, trial, "cost_mismatch")
    require(observation["model"] == run.MODEL and observation["tool_blocks"] == 0, trial, "model_or_tools")
    row.update(
        stop_reason=observation["stop_reason"], usage=usage, usd=str(cost),
        model=observation["model"], attempt_seconds=observation["attempt_seconds"],
        stream_seconds=observation["wall_seconds"],
        content_sha256=run.digest(run.pretty(observation["content"]).encode("utf-8")),
        thinking_summary_present=bool(block_text(observation, "thinking").strip()),
    )
    return row, attempt, observation


def require(condition, trial, problem):
    if not condition:
        raise ValueError(f"{trial}: {problem}")


def read_plan_rows(cases):
    public, plans, records = {}, {}, {}
    for topic, condition in run.ORDER:
        trial = f"{topic}-{condition}"
        row, attempt, obs = load_call(trial, run.plan_message(cases[topic], condition))
        records[trial] = (attempt, obs)
        row.update(topic=topic, condition=condition)
        saved = OBS / f"{trial}-check.json"
        if saved.exists():
            plan = None
            if obs["stop_reason"] == "end_turn":
                plan = run.decoded_plan(block_text(obs, "text"))
            checked = check.inspect_plan(plan, cases[topic], condition)
            selected = check.select_children(checked["tasks"])
            expected = {
                "stop_reason": obs["stop_reason"], "shape": checked["shape"], "graph": checked["graph"],
                "trace": checked["trace"], "selected": selected,
            }
            require(run.read(saved) == expected, trial, "plan_check_mismatch")
            task_ids = list(checked["tasks"])
            row.update(machine=expected, task_ids=task_ids)
            plans[trial] = (plan, checked, selected)
        public[trial] = row
    return public, plans, records


def read_child_rows(cases, oracle, parents, plans, records):
    rows = {}
    for parent, row in parents.items():
        for index in range(2):
            trial = f"{parent}-child{index + 1}"
            rows[trial] = {"parent": parent, "condition": row["condition"]}
            saved = OBS / f"{trial}-check.json"
            if parent not in plans:
                require(not saved.exists(), trial, "check_without_parent")
                continue
            plan, checked, selected = plans[parent]
            if index >= len(selected):
                if saved.exists():
                    expected = {"state": "NOT_SELECTED"}
                    require(run.read(saved) == expected, trial, "selection_mismatch")
                    rows[trial]["machine"] = expected
                continue
            topic = row["topic"]
            task_id = selected[index]
            task = checked["tasks"][task_id]
            material, blockers, unavailable, supplied = check.child_materials(
                cases[topic], oracle[topic], checked, task_id,
            )
            metadata = {"task": task_id, "blocked": blockers, "unavailable": unavailable, "replay": supplied}
            rows[trial].update(task=task_id, declared_input_names=task["inputs"],
                               declared_output_names=task["outputs"])
            blocked = blockers or not check.text_field(plan.get("shared")) or any(
                error.startswith(task_id + ":duplicate_") for error in checked["shape"]
            )
            if blocked or unavailable:
                expected = {**metadata, "state": "BLOCKED_BY_PLAN" if blocked else "REPLAY_UNAVAILABLE"}
            else:
                payload = run.child_message(task, plan["shared"], material)
                call, attempt, obs = load_call(trial, payload)
                records[trial] = (attempt, obs)
                rows[trial].update(call)
                rows[trial]["sent_material_names"] = list(material) if attempt else []
                if obs is None:
                    require(not saved.exists(), trial, "check_without_observation")
                    continue
                stop = obs["stop_reason"]
                if stop == "end_turn":
                    try:
                        outcome = check.check_child(block_text(obs, "text"), task, oracle[topic])
                    except ValueError:
                        outcome = {"state": "FORMAT"}
                else:
                    outcome = {"state": "INCOMPLETE", "stop_reason": stop}
                expected = {**metadata, **outcome}
            if saved.exists():
                require(run.read(saved) == expected, trial, "child_check_mismatch")
                rows[trial]["machine"] = {key: val for key, val in expected.items() if key != "detail"}
    return rows


def totals(rows):
    sent = [row for row in rows if "dispatch_jst" in row]
    observed = [row for row in sent if "usage" in row]
    thinking = [row["usage"].get("output_tokens_details", {}).get("thinking_tokens") for row in observed]
    output = sum(row["usage"]["output_tokens"] for row in observed)
    counted_thinking = sum(thinking) if all(type(count) is int for count in thinking) else None
    return {
        "dispatches": len(sent), "observed": len(observed),
        "input_tokens": sum(row["usage"]["input_tokens"] for row in observed),
        "output_tokens_including_thinking": output, "thinking_tokens": counted_thinking,
        "output_minus_thinking_tokens": output - counted_thinking if counted_thinking is not None else None,
        "stream_seconds": round(sum(row["stream_seconds"] for row in observed), 3),
        "attempt_seconds": round(sum(row["attempt_seconds"] for row in observed), 3),
        "api_equivalent_usd": str(sum((Decimal(row["usd"]) for row in observed), Decimal(0))),
        "summary_count": sum(row["thinking_summary_present"] for row in observed),
    }


def private_report(records):
    lines = ["# #31 試行別の記録（手元用）", ""]
    for trial, (attempt, obs) in records.items():
        if not attempt:
            continue
        lines.extend((f"## {trial}", "", "### 送信入力", "", attempt["messages"][0]["content"], ""))
        if obs:
            lines.extend(("### 推論要約", "", block_text(obs, "thinking") or "未取得", "",
                          "### 最終回答と成果物", "", block_text(obs, "text") or "未取得", ""))
    return "\n".join(lines)


def private_artifacts(children, records):
    artifacts = {}
    for trial, row in children.items():
        if row.get("machine", {}).get("state") != "MACHINE_PASS":
            continue
        _, observation = records[trial]
        outputs = check.decode(block_text(observation, "text"))["outputs"]
        for name, content in outputs.items():
            artifacts[PRIVATE / "artifacts" / trial / name] = run.pretty(content) + "\n"
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare against saved public data")
    args = parser.parse_args()
    cases, oracle, freeze = run.inputs()
    run.verify(freeze)
    parents, plans, records = read_plan_rows(cases)
    children = read_child_rows(cases, oracle, parents, plans, records)
    session = run.read(OBS / "run.json")
    ratings = run.read(RATINGS)
    all_rows = list(parents.values()) + list(children.values())
    overall = totals(all_rows)
    attempts = {trial for trial, (attempt, _) in records.items() if attempt}
    observed = {trial for trial, (_, obs) in records.items() if obs}
    require({file.name.removesuffix("-attempt.json") for file in OBS.glob("*-attempt.json")} == attempts,
            "run", "unexpected_attempt_file")
    require({file.name.removesuffix("-observation.json") for file in OBS.glob("*-observation.json")} == observed,
            "run", "unexpected_observation_file")
    require(overall["dispatches"] == session["calls"], "run", "dispatch_count_mismatch")
    require(set(session["observed"]) == observed, "run", "observed_ids_mismatch")
    require(Decimal(overall["api_equivalent_usd"]) == Decimal(session["known_usd"]),
            "run", "total_cost_mismatch")
    require(set(ratings["plans"]) == set(parents) and set(ratings["children"]) == set(children),
            "ratings", "trial_set_mismatch")
    for trial, plan_rating in ratings["plans"].items():
        require(set(plan_rating["requirements"]) == set(cases[parents[trial]["topic"]]["requirements"]),
                trial, "requirement_set_mismatch")
    result = {
        "preregistration_commit": "8dd7bbb6add4716454c480187b7d1457a943ac23",
        "run": session, "plans": parents, "children": children, "ratings": ratings,
        "totals": {"all": overall, "plans": totals(parents.values()), "children": totals(children.values())},
        "child_machine_states": dict(Counter(row.get("machine", {}).get("state", "UNEXECUTED")
                                             for row in children.values())),
    }
    for condition in ("B", "C"):
        result["totals"][condition] = {
            "plans": totals(row for row in parents.values() if row["condition"] == condition),
            "children": totals(row for row in children.values() if row["condition"] == condition),
        }
    data = run.pretty(result) + "\n"
    deliverables = {PUBLIC: data, PRIVATE / "all-trials.md": private_report(records),
                    **private_artifacts(children, records)}
    for path, text in deliverables.items():
        if args.check:
            require(path.read_text(encoding="utf-8") == text, path.name, "regenerated_content_mismatch")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    print(run.pretty(result["totals"]))


if __name__ == "__main__":
    main()
