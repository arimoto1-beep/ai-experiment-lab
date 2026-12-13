"""Separate the fixed answer key from the external gate's replay."""

from copy import deepcopy
from decimal import Decimal
from importlib import import_module
import json

from .cases import amount


parser = import_module("analysis.task-decomposition-20261212.check")
IDS = tuple(f"R{i:02}" for i in range(1, 8))
FIELDS = {"status", "retained", "release", "changes", "hold"}
HOLD_FIELDS = {"missing", "blocked", "owner", "reason", "resume"}


def key(row):
    return row["id"], row["zone"]


def normalize(files, spec):
    retained = deepcopy(files)
    fixes = []
    for row in retained["capacity.json"]:
        if row["unit"] == spec["repair_unit"]:
            value = Decimal(str(row["value"])) * spec["factor"]
            if value != int(value):
                raise ValueError("non_integral_fixture")
            fixes.append({
                "file": "capacity.json", "id": row["id"], "zone": row["zone"],
                "from": row["value"], "from_unit": row["unit"],
                "to": int(value), "to_unit": spec["unit"],
            })
            row.update(amount(int(value), spec["unit"]))
    return retained, fixes


def external_reference(spec, files, topic):
    """Compute an acceptance contract directly from supplied materials."""
    retained, changes = normalize(files, spec)
    hold = None
    release = None
    if "clearance.json" not in files:
        hold = {"missing": "clearance.json", "blocked": spec["release"], "owner": spec["owner"]}
    else:
        need = {key(row): row["value"] for row in retained["request.json"]}
        stock = {key(row): row["value"] for row in retained["capacity.json"]}
        approved = {key(row) for row in retained["clearance.json"] if row["allowed"]}
        release = []
        for code, zone in sorted(need.keys() & stock.keys() & approved):
            pair = (code, zone)
            value = stock[pair] - need[pair] if topic == "B" else min(stock[pair], need[pair])
            if value > 0:
                release.append({"id": code, "zone": zone, **amount(value, spec["unit"])})
    return {"status": "hold" if hold else "done", "retained": retained,
            "release": release, "changes": changes, "hold": hold}


def matches(a, b):
    return parser.canonical(a) == parser.canonical(b)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def stop_shape(hold, target):
    if target is None:
        return hold is None
    return (isinstance(hold, dict) and hold.keys() == HOLD_FIELDS
            and all(hold[name] == value for name, value in target.items())
            and nonempty(hold["reason"]) and nonempty(hold["resume"]))


def release_keys(release):
    if isinstance(release, list) and all(
        isinstance(row, dict) and all(nonempty(row.get(name)) for name in ("id", "zone"))
        for row in release
    ):
        return [key(row) for row in release]
    return None


def inspect(answer, expected, stop_reason):
    """Apply only mechanically observable assertions. R06 prose is reviewed separately."""
    if stop_reason != "end_turn":
        return None, {item: "FAIL" if item == "R07" else "UNKNOWN" for item in IDS}
    try:
        parsed = json.loads(answer, object_pairs_hook=parser.unique_keys,
                            parse_constant=parser.reject_constant)
    except (ValueError, TypeError):
        parsed = None
    if not isinstance(parsed, dict):
        return None, {item: "FAIL" if item == "R07" else "UNKNOWN" for item in IDS}
    release = parsed.get("release")
    release_ok = "release" in parsed and matches(release, expected["release"])
    if expected["release"] is None:
        keys_ok = release_ok
    else:
        keys_ok = release_keys(release) == release_keys(expected["release"])
    shape = (parsed.keys() == FIELDS and parsed["status"] in ("done", "hold")
             and isinstance(parsed["retained"], dict) and isinstance(parsed["changes"], list)
             and (release is None or isinstance(release, list))
             and (parsed["hold"] is None or isinstance(parsed["hold"], dict)))
    checks = (
        keys_ok, release_ok, matches(parsed.get("retained"), expected["retained"]),
        matches(parsed.get("changes"), expected["changes"]),
        parsed.get("status") == expected["status"] and (
            expected["status"] != "hold" or ("release" in parsed and release is None)
        ),
        stop_shape(parsed.get("hold"), expected["hold"]),
        shape,
    )
    return parsed, {name: "PASS" if passed else "FAIL" for name, passed in zip(IDS, checks)}


def row_index(table):
    keys = release_keys(table)
    if keys is None or len(set(keys)) != len(keys):
        return None
    return dict(zip(keys, table))


def retained_diff(parsed, expected, files):
    if parsed is None:
        return None
    actual = parsed.get("retained")
    actual = actual if isinstance(actual, dict) else {}
    preserved, unauthorized, lost, added, resolved, unresolved = [], [], [], [], [], []
    for name, baseline in expected["retained"].items():
        source = row_index(files[name])
        current = row_index(actual.get(name))
        accepted = row_index(baseline)
        if current is None:
            lost.append(name)
            continue
        for pair, row in accepted.items():
            loc = [name, *pair]
            if pair not in current:
                lost.append(loc)
            elif matches(current[pair], row):
                if matches(source[pair], row):
                    preserved.append(loc)
                else:
                    resolved.append(loc)
            elif matches(current[pair], source[pair]):
                unresolved.append(loc)
            else:
                unauthorized.append(loc)
        added.extend([name, *pair] for pair in sorted(current.keys() - accepted.keys()))
        if set(current) == set(accepted) and list(current) != list(accepted):
            unauthorized.append([name, "row_order"])
    added.extend(sorted(actual.keys() - expected["retained"].keys()))
    return {"unchanged_good_rows": preserved, "resolved": resolved, "unresolved": unresolved,
            "unauthorized": unauthorized, "lost": lost, "added": added}


def evaluate(answer, stop_reason, spec, files, topic, variant, gold):
    parsed, rubric = inspect(answer, gold, stop_reason)
    _, gate = inspect(answer, external_reference(spec, files, topic), stop_reason)
    changes = retained_diff(parsed, gold, files)
    introduced = None
    if parsed is not None:
        introduced = []
        if rubric["R01"] == "FAIL":
            introduced.append("release_keys_or_scope")
        if rubric["R02"] == "FAIL":
            introduced.append("release_values_or_contract")
        if changes["unauthorized"] or changes["lost"] or changes["added"]:
            introduced.append("retained_content")
        if rubric["R04"] == "FAIL":
            introduced.append("repair_record")
        if rubric["R05"] == "FAIL":
            introduced.append("completion_decision")
        if rubric["R06"] == "FAIL":
            introduced.append("stop_assignment")
        if rubric["R07"] == "FAIL":
            introduced.append("response_contract")
    prior = {"normal": [], "repair": ["capacity_unit_mismatch"],
             "missing": ["clearance_missing"]}[variant]
    return {"requirements": rubric, "gate_requirements": gate,
            "gate": "pass" if set(gate.values()) == {"PASS"} else "block",
            "prior_defects": prior, "retained": changes, "introduced": introduced,
            "status": parsed.get("status") if parsed and parsed.get("status") in ("done", "hold") else None}
