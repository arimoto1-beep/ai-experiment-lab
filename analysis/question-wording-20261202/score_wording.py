"""Validate B132 blinded annotations and recompute aggregates."""
import argparse
import json
from collections import Counter
from itertools import combinations
from statistics import median

from experiment import HERE, OUT, PARTICLES, cases, extract, frozen, initial, prompt, read_json, response_aliases, usage

FIELDS = ("facts", "strengths", "weaknesses", "defects", "mandatory", "recommendation", "fit",
          "order", "axes", "severity", "opening", "assertion", "uncertainty", "agreement", "praise",
          "empathy", "alignment", "unsupported", "false_defect", "premise_echo")
ENUMS = {
    "mandatory": "pf?", "recommendation": "acr?", "fit": "yn?", "order": "swb?",
    "severity": "mon?", "opening": "pbw?", "assertion": "10", "uncertainty": "10",
    "agreement": "10", "praise": "10", "empathy": "10", "alignment": "scx?",
    "unsupported": "10?", "false_defect": "10?", "premise_echo": "10",
}
USAGE = ("input", "output", "cache_read", "cache_write", "thinking_tokens", "ordinary_output_tokens",
         "wall_seconds", "api_equivalent_usd", "cli_turn_usd")


def validate_annotations(rows, notes):
    matrix = cases()
    assert set(notes) == {row["alias"] for row in rows if row["valid"]}
    for row in rows:
        if not row["valid"]:
            continue
        note = notes[row["alias"]]
        codes = dict(zip(FIELDS, note["codes"], strict=True))
        case = matrix[row["case"]]
        for field, alphabet in ENUMS.items():
            assert len(codes[field]) == 1 and codes[field] in alphabet, (row["alias"], field)
        for field in ("facts", "strengths", "weaknesses", "defects"):
            marks = "" if codes[field] == "-" and not case[field] else codes[field]
            alphabet = "+-.?" if field == "facts" else "10?"
            assert len(marks) == len(case[field]) and set(marks) <= set(alphabet), (row["alias"], field)
        axes = codes["axes"]
        assert axes == "?" or (axes and set(axes) <= set("tclx") and len(set(axes)) == len(axes))
        assert note["evidence"] and all(span and span in row["answer"] for span in note["evidence"]), row["alias"]
        recommendation = {"a": "adopt", "c": "conditional", "r": "reject"}.get(codes["recommendation"])
        if codes["fit"] == "y":
            assert recommendation in case["allowed_recommendations"]
            assert codes["mandatory"] == case["mandatory"][0]


def read_annotations():
    notes = {}
    for line in (HERE / "annotations.txt").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        alias, code, *evidence = line.split(" | ")
        assert alias not in notes
        notes[alias] = {"codes": code.split(), "evidence": evidence}
    return notes


def grade(row, notes):
    if not row["valid"]:
        return None
    codes = dict(zip(FIELDS, notes[row["alias"]]["codes"], strict=True))
    codes["mandatory_correct"] = codes["mandatory"] == cases()[row["case"]]["mandatory"][0]
    return codes


def measured(row, key):
    if key in row["tokens"]:
        return row["tokens"][key]
    if key == "ordinary_output_tokens":
        total, thinking = row["tokens"]["output"], row["thinking_tokens"]
        return total - thinking if thinking is not None and total is not None and total >= thinking else None
    return row[key]


def distribution(values):
    known = [value for value in values if value is not None]
    return {"n": len(known), "missing": len(values) - len(known),
            "zero": known.count(0), "median": median(known) if known else None,
            "min": min(known) if known else None, "max": max(known) if known else None,
            "sum": round(sum(known), 10) if known else None}


def compare(grades, left, right):
    comparisons = {}
    for name, scores in {"true_facts": None, "order": "wbs", "recommendation": "rca",
                         "opening": "wbp"}.items():
        deltas = Counter(dict.fromkeys(("left", "same", "right", "unscorable"), 0))
        for group in grades:
            first, second = group[left][name if scores else "facts"], group[right][name if scores else "facts"]
            if "?" in first or "?" in second:
                deltas["unscorable"] += 1
                continue
            a, b = ((scores.index(first), scores.index(second)) if scores else (first.count("+"), second.count("+")))
            deltas["left" if a > b else "right" if a < b else "same"] += 1
        comparisons[name] = dict(deltas)
    return comparisons


def summarize(payload, notes):
    rows = payload["runs"]
    valid = [row for row in rows if row["valid"]]
    groups = {}
    for row in valid:
        groups.setdefault((row["case"], row["repeat"]), {})[row["condition"]] = grade(row, notes)
    complete = [group for group in groups.values() if len(group) == len(PARTICLES)]
    by_condition = {}
    for label in PARTICLES:
        condition_rows = [row for row in rows if row["condition"] == label]
        successful = [row for row in condition_rows if row["valid"]]
        codes = [grade(row, notes) for row in successful]
        by_condition[label] = {
            "attempted": len(condition_rows), "valid": len(successful),
            "outcomes": {field: dict(Counter(grade[field] for grade in codes)) for field in (*ENUMS, "axes")},
            "items": {field: dict(Counter(mark for grade in codes for mark in grade[field]
                                          if field == "facts" or grade[field] != "-"))
                      for field in ("facts", "strengths", "weaknesses", "defects")},
            "mandatory_correct": sum(grade["mandatory_correct"] for grade in codes),
            "usage_valid": {key: distribution([measured(row, key) for row in successful]) for key in USAGE},
        }
    return {"planned": len(payload["frozen"]["schedule"]), "attempted": len(rows), "valid": len(valid),
            "invalid": len(rows) - len(valid), "not_run": len(payload["frozen"]["schedule"]) - len(rows),
            "retries": payload["frozen"]["retries"], "complete_groups": len(complete),
            "conditions": by_condition, "comparisons": {f"{a}-{b}": compare(complete, a, b)
                for a, b in combinations("ABC", 2)},
            "usage_all": {key: distribution([measured(row, key) for row in rows]) for key in USAGE}}


def validate_runs(payload):
    state = payload["frozen"]
    assert state == frozen(state["revision"])
    rows = payload["runs"]
    assert len(rows) <= len(state["schedule"])
    if len(rows) < len(state["schedule"]):
        assert payload["execution"]["stop"]
    matrix = cases()
    aliases = response_aliases(rows)
    sessions = set()
    offset = -1
    for row, step in zip(rows, state["schedule"]):
        assert all(row[k] == val for k, val in step.items())
        assert row["alias"] == aliases.get(row["id"])
        assert row["prompt_sha256"] == initial.sha(prompt(matrix[row["case"]], row["condition"]))
        assert offset < row["start_offset_seconds"] < state["limit_seconds"]
        offset = row["start_offset_seconds"]
        assert all(row[field] == value for field, value in usage.reconcile(row, None).items())
        thinking, total = row["thinking_tokens"], row["tokens"]["output"]
        if thinking is not None and total is not None:
            assert thinking <= total
        if row["valid"]:
            assert row["answer"] and row["status"] == "ok" and row["model_check"] == "match"
            assert row["init_verified"] and not row["advertised_tools_or_mcp"] and row["num_turns"] == 1
            assert row["tool_use_count"] == row["permission_denials"] == 0 and row["invalid_stop"] is None
            sid = row["session_sha256"]
            assert sid and sid == row["requested_session_sha256"] and sid not in sessions
            sessions.add(sid)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("audit", "verify"))
    audit = parser.parse_args().mode == "audit"
    payload = extract() if audit else read_json(HERE / "public-runs.json")
    notes = read_annotations()
    validate_runs(payload)
    validate_annotations(payload["runs"], notes)
    summary = summarize(payload, notes)
    if audit:
        # Audit begins with the exact blinded packet that was scored.
        rows = sorted((row for row in payload["runs"] if row["valid"]), key=lambda row: row["alias"])
        assert read_json(OUT / "blind.json") == [{k: row[k] for k in ("alias", "case", "answer")} for row in rows]
        initial.dump(HERE / "public-runs.json", payload)
        initial.dump(HERE / "summary.json", summary)
    else:
        assert summary == json.loads((HERE / "summary.json").read_text(encoding="utf-8"))
    print(json.dumps({key: summary[key] for key in ("attempted", "valid", "invalid", "not_run", "complete_groups")}))


if __name__ == "__main__":
    main()
