"""Deterministic checks for B272. A clean check covers structure only."""

import json
import re


PLAN_TEXT = ("shared", "assembly")
TASK_TEXT = ("id", "purpose", "instructions", "constraints", "done")
TASK_LISTS = ("inputs", "outputs", "depends_on")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("non_json_constant")


def decode(answer):
    body = answer.strip().replace("\r\n", "\n")
    if body.startswith("```json\n") and body.endswith("\n```"):
        body = body[8:-4]
    return json.loads(body, object_pairs_hook=unique_keys, parse_constant=reject_constant)


def text_field(value):
    return isinstance(value, str) and bool(value.strip())


def names(value):
    return isinstance(value, list) and all(isinstance(item, str) and NAME.fullmatch(item) for item in value)


def task_shape(task):
    return (
        isinstance(task, dict)
        and all(text_field(task.get(field)) for field in TASK_TEXT)
        and NAME.fullmatch(task["id"]) is not None
        and all(names(task.get(field)) for field in TASK_LISTS)
        and bool(task["outputs"])
    )


def ancestor_ids(task_id, tasks):
    seen = set()
    pending = list(tasks[task_id]["depends_on"])
    while pending:
        previous = pending.pop()
        if previous in tasks and previous not in seen:
            seen.add(previous)
            pending.extend(tasks[previous]["depends_on"])
    return seen


def inspect_plan(plan, case, condition):
    required = set(case["requirements"])
    if not isinstance(plan, dict) or not isinstance(plan.get("tasks"), list):
        return {"shape": ["missing_tasks_array"], "graph": [], "trace": None, "tasks": {}}
    shape = [field for field in PLAN_TEXT if not text_field(plan.get(field))]
    if not plan["tasks"]:
        shape.append("empty_tasks")
    rows = plan["tasks"]
    malformed = [str(i) for i, row in enumerate(rows, 1) if not task_shape(row)]
    shape.extend("invalid_task_row:" + i for i in malformed)
    if malformed:
        return {"shape": shape, "graph": [], "trace": None, "tasks": {}}
    tasks = {row["id"]: row for row in rows}
    if len(tasks) != len(rows):
        return {"shape": shape + ["duplicate_task_id"], "graph": [], "trace": None, "tasks": {}}
    sources = set(case["sources"])
    graph, trace_errors, covered = [], [], set()
    producers = {}
    for task_id, task in tasks.items():
        for field in TASK_LISTS:
            if len(set(task[field])) != len(task[field]):
                shape.append(f"{task_id}:duplicate_{field}")
        for artifact in task["outputs"]:
            producers.setdefault(artifact, set()).add(task_id)
            if artifact in sources:
                graph.append(f"{task_id}:source_overwrite:{artifact}")
        tokens = task.get("requirement_ids")
        if tokens is None and condition == "B":
            continue
        if not names(tokens):
            trace_errors.append(f"{task_id}:missing_or_invalid_requirement_ids")
            continue
        if condition == "C" and not tokens:
            trace_errors.append(f"{task_id}:empty_requirement_ids")
        if len(set(tokens)) != len(tokens):
            trace_errors.append(f"{task_id}:duplicate_requirement_id")
        covered.update(set(tokens) & required)
        trace_errors.extend(f"{task_id}:unknown_id:{item}" for item in sorted(set(tokens) - required))
    for artifact, owners in producers.items():
        if len(owners) > 1:
            graph.append("multiple_producers:" + artifact)
    for task_id, task in tasks.items():
        deps = set(task["depends_on"])
        graph.extend(f"{task_id}:undefined_dependency:{dep}" for dep in sorted(deps - tasks.keys()))
        if task_id in ancestor_ids(task_id, tasks):
            graph.append(f"{task_id}:cycle")
        used = set()
        for artifact in task["inputs"]:
            if artifact in sources:
                continue
            owners = producers.get(artifact, set())
            if len(owners) == 1 and owners <= deps and task_id not in owners:
                used.update(owners)
            else:
                graph.append(f"{task_id}:unwired_input:{artifact}")
        graph.extend(f"{task_id}:dependency_without_declared_input:{dep}"
                     for dep in sorted((deps & tasks.keys()) - used))
    graph.extend("missing_deliverable:" + item for item in case["deliverables"] if item not in producers)
    return {
        "shape": shape, "graph": graph, "tasks": tasks,
        "trace": {"present": sorted(covered), "missing": sorted(required - covered), "errors": trace_errors},
    }


def select_children(tasks):
    """First structurally recognizable independent and dependent rows, then next in order."""
    independent = next((key for key, row in tasks.items() if not row["depends_on"]), None)
    dependent = next((key for key, row in tasks.items() if row["depends_on"]), None)
    selected = [key for key in (independent, dependent) if key is not None]
    return (selected + [key for key in tasks if key not in selected])[:2]


def child_materials(case, oracle, reviewed, task_id):
    task = reviewed["tasks"][task_id]
    direct = [reviewed["tasks"][key] for key in task["depends_on"] if key in reviewed["tasks"]]
    related = {task_id} | ancestor_ids(task_id, reviewed["tasks"])
    blockers = [
        issue for issue in reviewed["graph"]
        if issue.split(":")[0] in related and ":dependency_without_declared_input:" not in issue
    ]
    material, unavailable, supplied = {}, [], []
    for name in task["inputs"]:
        if name in case["sources"]:
            material[name] = case["sources"][name]
        elif name in oracle["relay"] and any(name in source["outputs"] for source in direct):
            material[name] = oracle["outputs"][name]
            supplied.append(name)
        else:
            unavailable.append(name)
    return material, blockers, unavailable, supplied


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def check_child(answer, task, oracle):
    result = decode(answer)
    if not isinstance(result, dict) or result.get("status") not in ("done", "needs_info"):
        return {"state": "FORMAT", "outputs": {}}
    if result["status"] == "needs_info":
        return {"state": "NEEDS_INFO", "outputs": {}, "detail": result.get("detail")}
    produced = result.get("outputs")
    if not isinstance(produced, dict) or set(produced) != set(task["outputs"]):
        return {"state": "FAIL_OUTPUT_SET", "outputs": {}}
    observed = {}
    for name, value in produced.items():
        if name not in oracle["outputs"]:
            observed[name] = "UNCHECKED"
        else:
            expected = oracle["outputs"][name]
            observed[name] = "PASS" if canonical(expected) == canonical(value) else "FAIL"
    if "FAIL" in observed.values():
        state = "FAIL_VALUE"
    elif "UNCHECKED" in observed.values():
        state = "UNCHECKED"
    else:
        state = "MACHINE_PASS"
    return {"state": state, "outputs": observed}
