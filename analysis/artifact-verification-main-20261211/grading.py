"""Frozen format and pass-through rules for the 36-trial comparison."""

import re


FIELD = re.compile(r"^\s*(B\d\d)\s+(PASS|FAIL|UNKNOWN|UNCHECKED)\s*\|\s*(.*?)\s*$")
NOTE = re.compile(r"^\s*NOTE\s*\|\s*(.*?)\s*$")
NO_CONCERN = {"", "なし", "なし。", "特になし", "特になし。", "none", "none."}


def body(observation, kind):
    return "\n\n".join(block["content"] for block in observation["content"] if block["type"] == kind)


def parse(text, valid):
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    verdict = first if first in {"PASS", "FAIL", "UNKNOWN"} else "FORMAT"
    if not valid or not first:
        verdict = "INVALID"
    requirements, notes, other, duplicates = {}, [], [], set()
    for line in text.strip().splitlines()[1:]:
        if not line.strip():
            continue
        match = FIELD.fullmatch(line)
        if match:
            key, status, reason = match.groups()
            if key in requirements:
                duplicates.add(key)
            requirements[key] = {"state": status, "reason": reason}
            continue
        match = NOTE.fullmatch(line)
        if match:
            if match[1].strip().lower() not in NO_CONCERN:
                notes.append(match[1])
        else:
            other.append(line)
    for key in duplicates:
        del requirements[key]
    if verdict == "INVALID":
        requirements = {}
    return {
        "verdict": verdict, "requirements": requirements, "notes": notes, "other": other,
        "duplicates": sorted(duplicates),
    }


def gates(ai, machine, expanded, outside_concern=False):
    ai_accepts = ai["verdict"] == "PASS"
    base = {key: row["state"] for key, row in machine["requirements"].items()}
    ai_covers_missing = all(
        state == "PASS" or (state == "UNCHECKED" and
                            ai["requirements"].get(key, {}).get("state") == "PASS" and
                            bool(ai["requirements"].get(key, {}).get("reason")))
        for key, state in base.items()
    )
    baseline_accepts = machine["verdict"] == "PASS"
    expanded_accepts = expanded["verdict"] == "PASS"
    return {
        "mechanical_current": baseline_accepts,
        "ai_full": ai_accepts,
        "mechanical_expanded": expanded_accepts,
        "sim_fill_unchecked": ai_covers_missing,
        "sim_current_and_ai": baseline_accepts and ai_accepts,
        "sim_expanded_and_ai": expanded_accepts and ai_accepts,
        "sim_stop_on_any_outside_concern": ai_accepts and not (outside_concern or ai["notes"]),
        "sim_current_covered_only": all(state in {"PASS", "UNCHECKED"} for state in base.values()),
    }
