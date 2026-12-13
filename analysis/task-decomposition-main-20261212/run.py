"""Run the frozen main study in two phases with one shared deadline and budget."""

import argparse
from copy import deepcopy
from decimal import Decimal
import os
import platform
import subprocess
import sys
import time

from ai_lab.personal_api import ApiError, Limits, PersonalApi
from ai_lab.windows_credentials import CredentialError

from . import prepare, transport


pilot = prepare.pilot
check = pilot.check
PRIVATE = prepare.PRIVATE
OBS = PRIVATE / "observations"
SEMANTIC = PRIVATE / "parent-ratings.json"
MODEL = transport.MODEL
LIMITS = Limits(46, Decimal("0.2064384"), 2700)


def frozen():
    manifest, artifacts = prepare.prepare()
    prepare.require(manifest == pilot.read(prepare.MANIFEST)
                    and artifacts == pilot.read(prepare.INPUTS), "freeze_mismatch")
    return artifacts


def catalogs():
    cases, oracle, _ = pilot.inputs()
    cases["X"] = pilot.read(PRIVATE / "challenge.json")
    oracle["X"] = pilot.read(PRIVATE / "challenge-oracle.json")
    return cases, oracle


def text_block(obs, kind="text"):
    return "\n".join(block["content"] for block in obs["content"] if block["type"] == kind)


def classify_parent(row, obs, case):
    stop = obs["stop_reason"]
    answer = text_block(obs)
    plan = pilot.decoded_plan(answer) if stop == "end_turn" else None
    if stop != "end_turn":
        state = "OUTPUT_CAP" if stop == "max_tokens" else "OTHER_STOP"
    elif isinstance(plan, dict):
        state = "END_JSON"
    elif row["condition"] == "A" and answer.strip():
        state = "END_PROSE"
    else:
        state = "FORMAT"
    if row["condition"] == "A" and not isinstance(plan, dict):
        return {"state": state, "machine": None}
    scored = check.inspect_plan(plan, case, "C" if row["condition"] == "D" else row["condition"])
    return {"state": state, "machine": {key: value for key, value in scored.items() if key != "tasks"}}


def anchor_packet(slot, parent, obs, case, oracle):
    if obs["stop_reason"] != "end_turn":
        return {"state": "PARENT_INCOMPLETE"}, None
    plan = pilot.decoded_plan(text_block(obs))
    if not isinstance(plan, dict) or not isinstance(plan.get("tasks"), list) or any(
        not isinstance(row, dict) or not check.text_field(row.get("id"))
        or not check.names(row.get("outputs")) for row in plan["tasks"]
    ):
        return {"state": "ROLE_UNREADABLE"}, None
    task_id = prepare.select_anchor(plan, slot["output"])
    if task_id is None:
        return {"state": "ROLE_MISMATCH"}, None
    matching = [row for row in plan["tasks"] if row.get("id") == task_id]
    if (len(matching) != 1 or not check.task_shape(matching[0])
            or not check.text_field(plan.get("shared"))):
        return {"state": "ROLE_UNREADABLE"}, None
    task = matching[0]
    material, relay, unavailable = {}, [], []
    task_ids = [row.get("id") for row in plan["tasks"]]
    for name in task["inputs"]:
        if name in case["sources"]:
            material[name] = case["sources"][name]
            continue
        owners = [row.get("id") for row in plan["tasks"] if name in row["outputs"]]
        if (name in oracle["relay"] and len(owners) == 1 and task_ids.count(owners[0]) == 1
                and owners[0] != task_id and owners[0] in task["depends_on"]):
            material[name] = oracle["outputs"][name]
            relay.append(name)
        else:
            unavailable.append(name)
    row = {"task": task_id, "inputs": list(material), "relay": relay, "unavailable": unavailable}
    if unavailable:
        return {**row, "state": "REPLAY_UNAVAILABLE"}, None
    return {**row, "state": "SELECTED"}, pilot.child_message(task, plan["shared"], material)


def save(folder, trial, suffix, data):
    pilot.write_json(folder / f"{trial}-{suffix}.json", data)


def dispatch(client, folder, row):
    trial, message, cap = row["id"], row["messages"], row["max_output"]
    started = time.monotonic()

    def before_dispatch(count, reserve):
        save(folder, trial, "attempt", {
            "messages": message, "input_sha256": prepare.digest_json(message),
            "max_tokens": cap, "input_estimate": count, "reservation_usd": str(reserve),
            "dispatch_jst": pilot.now(),
        })

    obs, cost = transport.complete(client, message, cap, before_dispatch)
    obs.update(attempt_seconds=time.monotonic() - started, usd=str(cost))
    save(folder, trial, "observation", obs)
    if obs["model"] != MODEL or obs["tool_blocks"]:
        raise ApiError("unexpected_model_or_tools")
    print(trial, obs["stop_reason"], flush=True)
    return obs


def start_client(state=None):
    client = PersonalApi("anthropic", LIMITS)
    budget = client.budget
    if state is not None:
        remaining = min(state["deadline_mono"] - time.monotonic(), state["deadline_epoch"] - time.time())
        if remaining <= 0:
            raise ApiError("time_limit")
        budget.deadline = time.monotonic() + remaining
        budget.calls = state["calls"]
        budget.estimated = Decimal(state["known_usd"])
        budget.reserved = Decimal(state["reserved_usd"])
        budget.unsettled = state["unsettled"]
    return client


def phase_record(client, started, finished, failure, deadline_epoch):
    budget = client.budget
    return {
        "started_jst": started, "finished_jst": pilot.now(), "observed": finished,
        "failure": failure, "deadline_mono": budget.deadline, "deadline_epoch": deadline_epoch,
        "calls": budget.calls, "known_usd": str(budget.estimated), "reserved_usd": str(budget.reserved),
        "unsettled": budget.unsettled, "python": platform.python_version(), "os": platform.system(),
    }


def error_record(trial, error):
    return {"trial": trial, "reason": "io_error" if isinstance(error, OSError) else str(error)}


def parents(bundle, cases):
    OBS.mkdir(exist_ok=False)
    folder = OBS / "parents"
    folder.mkdir()
    started = pilot.now()
    client = start_client()
    deadline_epoch = time.time() + LIMITS.seconds
    finished, trial, failure = [], None, None
    try:
        for row in bundle["parents"]:
            trial = row["id"]
            case = cases[row["topic"]]
            if row.get("source") == "missing":
                case = deepcopy(case)
                case["sources"].pop("holds.json")
            obs = dispatch(client, folder, row)
            save(folder, trial, "check", classify_parent(row, obs, case))
            finished.append(trial)
    except (ApiError, CredentialError, OSError, ValueError) as error:
        failure = error_record(trial, error)
    pilot.write_json(OBS / "parents.json", phase_record(client, started, finished, failure, deadline_epoch))
    return failure is not None


def evaluate_child(obs, output, oracle):
    if obs["stop_reason"] != "end_turn":
        return {"state": "INCOMPLETE", "stop_reason": obs["stop_reason"]}
    try:
        return check.check_child(text_block(obs), {"outputs": [output]}, oracle)
    except ValueError:
        return {"state": "FORMAT"}


def children(bundle, cases, oracle):
    parent_status = pilot.read(OBS / "parents.json")
    planned = {row["id"]: row for row in bundle["parents"]}
    prepare.require(parent_status["failure"] is None and set(parent_status["observed"]) == set(planned),
                    "parent_phase_not_complete")
    grading = pilot.read(SEMANTIC)
    prepare.require(set(grading) == set(planned), "semantic_coverage")
    folder = OBS / "children"
    folder.mkdir(exist_ok=False)
    started = pilot.now()
    client = start_client(parent_status)
    save(folder, "phase", "preflight", {"parent_grades_sha256": prepare.digest_json(grading)})
    finished, trial, failure = [], None, None
    try:
        for slot in bundle["child_slots"]:
            trial = slot["id"]
            parent = planned[slot["parent"]]
            topic = parent["topic"]
            path = OBS / "parents" / f"{slot['parent']}-observation.json"
            routing, message = anchor_packet(slot, parent, pilot.read(path), cases[topic], oracle[topic])
            save(folder, trial, "route", routing)
            if message is None:
                continue
            obs = dispatch(client, folder, {**slot, "messages": message})
            save(folder, trial, "check", evaluate_child(obs, slot["output"], oracle[topic]))
            finished.append(trial)
        for row in bundle["fixed_children"]:
            trial = row["id"]
            obs = dispatch(client, folder, row)
            save(folder, trial, "check", evaluate_child(obs, "roomable.json", oracle["X"]))
            finished.append(trial)
    except (ApiError, CredentialError, OSError, ValueError) as error:
        failure = error_record(trial, error)
    pilot.write_json(OBS / "children.json",
                     phase_record(client, started, finished, failure, parent_status["deadline_epoch"]))
    return failure is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("parents", "children"))
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        bundle = frozen()
        cases, oracle = catalogs()
        return parents(bundle, cases) if args.phase == "parents" else children(bundle, cases, oracle)
    timeout = LIMITS.seconds
    if args.phase == "children":
        status = pilot.read(OBS / "parents.json")
        timeout = min(status["deadline_mono"] - time.monotonic(), status["deadline_epoch"] - time.time())
        if timeout <= 0:
            parser.exit(1, "Shared deadline reached before child phase.\n")
    env = {key: value for key, value in os.environ.items() if key.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        return subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name, args.phase, "--worker"],
            env=env, timeout=timeout, check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        parser.exit(1, "Shared deadline reached. Inspect private attempt records.\n")


if __name__ == "__main__":
    raise SystemExit(main())
