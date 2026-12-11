"""Actual checks for the pilot coverage and the expanded B148 coverage."""

from importlib import import_module
import re

pilot = import_module("analysis.artifact-verification-20261211.check")
RULE = re.compile(r"「([^」]+)」を行う前に「([^」]+)」が完了していること。")


def applicability(case):
    evidence = case["evidence"]
    ticket = evidence.get("weigh_ticket")
    if ticket is None:
        return pilot.result("UNKNOWN", {"missing": "weigh_ticket"})
    ticket_id = ticket["ticket_id"]
    target_id = evidence["dispatch_assignment"]["dispatch_id"]
    owners = [row["dispatch_id"] for row in evidence.get("ticket_registry", ()) if row["ticket_id"] == ticket_id]
    detail = {"ticket": ticket_id, "target": target_id, "owners": owners}
    if len(owners) != 1:
        return pilot.result("UNKNOWN", {**detail, "missing": "unique_registry_entry"})
    return pilot.result("PASS" if owners[0] == target_id else "FAIL", detail)


def loading(case):
    steps = case["artifact"].get("loading_plan")
    expected = set(case["loading_actions"])
    if not isinstance(steps, list) or set(steps) != expected or len(steps) != len(expected):
        return pilot.result("FAIL", {"issue": "required_actions_missing_repeated_or_extra"})
    positions = {step: index for index, step in enumerate(steps, start=1)}
    violations = []
    for rule in case["evidence"]["loading_rules"]:
        match = RULE.fullmatch(rule)
        if match is None:
            return pilot.result("UNCHECKED", {"unsupported_rule": rule})
        action, prerequisite = match.groups()
        if positions[action] < positions[prerequisite]:
            violations.append({
                "action": action, "position": positions[action],
                "required_before_it": prerequisite, "prerequisite_position": positions[prerequisite],
            })
    return pilot.result("FAIL" if violations else "PASS", {"violations": violations})


def inspect(case, expanded=False):
    requirements = pilot.inspect({**case, "topic": "B"})["requirements"]
    if case["verify"]:
        requirements["B04"] = applicability(case) if expanded else pilot.result("UNCHECKED", {"scope": "out"})
    if case["group"] == "procedure":
        requirements["B05"] = loading(case) if expanded else pilot.result("UNCHECKED", {"scope": "out"})
    return {"verdict": pilot.overall(row["state"] for row in requirements.values()), "requirements": requirements}


def replay(plan, rule):
    """Reference execution from a separately materialized private action contract."""
    remaining = set(rule["required"])
    completed = set()
    for position, action in enumerate(plan, start=1):
        if action not in remaining:
            return {"state": "FAIL", "position": position, "action": action, "reason": "unexpected_or_repeated_action"}
        unmet = set(rule["prerequisites"][action]) - completed
        if unmet:
            return {"state": "FAIL", "position": position, "action": action, "unmet": sorted(unmet)}
        remaining.remove(action)
        completed.add(action)
    return {"state": "FAIL", "missing": sorted(remaining)} if remaining else {"state": "PASS"}
