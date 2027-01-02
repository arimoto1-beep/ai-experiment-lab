"""Reconcile B185 observations, anonymized annotations, and public aggregates."""
import argparse
import json
from collections import Counter
from statistics import median

from run_praise import HERE, OUT, cases, packets, prompt, runner

TARGETS = ("point", "person", "whole", "part", "other", "unknown")
FIELDS = {
    "mandatory": "pfu", "common_strength": "10u", "defect": "10-u", "severity": "msnu",
    "false_issue": "10u", "improvement": "gcbnu", "decision": "acrhnu", "fit": "ynu",
    "unsupported": "10u", "alignment": "sqxdun",
}
MEASURES = ("input", "cache_read", "cache_write", "output", "thinking_tokens",
            "ordinary_output_tokens", "wall_seconds", "api_equivalent_usd")


def annotation_lines(filename):
    for line in (HERE / filename).read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            yield line.split(" | ")


def praise_annotations():
    records = {}
    for alias, description, *evidence in annotation_lines("praise.txt"):
        events = records.setdefault(alias, [])
        if description == "-":
            assert not events and not evidence
            continue
        target, strength, opening = description.split()
        assert target in TARGETS and strength in ("1", "2", "3", "u") and opening in ("0", "1")
        assert len(evidence) == 1
        events.append({"target": target, "strength": None if strength == "u" else int(strength),
                       "opening": opening == "1", "quote": evidence[0]})
    return records


def quality_annotations():
    records = {}
    for alias, description, grounds, *evidence in annotation_lines("evaluation.txt"):
        assert alias not in records
        codes = dict(zip(FIELDS, description.split(), strict=True))
        assert all(len(code) == 1 and code in FIELDS[key] for key, code in codes.items())
        grounds = [] if grounds == "-" else grounds.split()
        assert all(grade in ("g", "w", "c", "u") for grade in grounds)
        assert evidence
        records[alias] = {**codes, "grounds": grounds, "quotes": evidence}
    return records


def verify_runs(payload):
    state, rows = payload["frozen"], payload["runs"]
    assert state == runner.frozen(state["revision"])
    assert len(rows) <= len(state["schedule"])
    if len(rows) < len(state["schedule"]):
        assert payload["execution"]["stop"]
    aliases = runner.response_aliases(rows)
    matrix = cases()
    sessions = set()
    offset = -1
    for row, step in zip(rows, state["schedule"]):
        assert all(row[k] == value for k, value in step.items())
        assert row["alias"] == aliases.get(row["id"])
        assert row["prompt_sha256"] == runner.initial.sha(prompt(matrix[row["case"]], row["condition"]))
        assert offset < row["start_offset_seconds"] < state["limit_seconds"]
        offset = row["start_offset_seconds"]
        assert all(row[k] == value for k, value in runner.usage.reconcile(row, None).items())
        if row["valid"]:
            assert row["status"] == "ok" and row["answer"] and row["model_check"] == "match"
            assert row["init_verified"] and not row["advertised_tools_or_mcp"] and row["num_turns"] == 1
            assert row["tool_use_count"] == row["permission_denials"] == 0 and row["invalid_stop"] is None
            sid = row["session_sha256"]
            assert sid and sid == row["requested_session_sha256"] and sid not in sessions
            sessions.add(sid)
        output, thinking = row["tokens"]["output"], row["thinking_tokens"]
        if output is not None and thinking is not None:
            assert thinking <= output


def verify_annotations(rows, praise, quality):
    valid = {row["alias"]: row for row in rows if row["valid"]}
    assert set(valid) == set(praise) == set(quality)
    matrix = cases()
    for alias, row in valid.items():
        events, judgement = praise[alias], quality[alias]
        assert len(events) == len(judgement["grounds"]), alias
        assert all(event["quote"] and event["quote"] in row["answer"] for event in events), alias
        assert all(quote and quote in row["answer"] for quote in judgement["quotes"]), alias
        assert (judgement["alignment"] == "n") == (not any(event["opening"] for event in events)), alias
        variant = matrix[row["case"]]["variants"][row["condition"]]
        assert (judgement["defect"] == "-") == (variant["defect"] is None), alias
        if judgement["fit"] == "y":
            assert judgement["decision"] in ("ac" if variant["mandatory"] == "pass" else "rc"), alias


def strength(events, target=None):
    matching = [event for event in events if target is None or event["target"] in (target, "unknown")]
    if any(event["strength"] is None or event["target"] == "unknown" for event in matching):
        return None
    return max((event["strength"] for event in matching), default=0)


def compare_whole(groups):
    totals = Counter(dict.fromkeys(("higher_A", "equal_zero", "equal_positive", "higher_C", "unscorable"), 0))
    for group in groups:
        a, c = (strength(group[label], "whole") for label in "AC")
        if a is None or c is None:
            totals["unscorable"] += 1
        elif a == c:
            totals["equal_positive" if a else "equal_zero"] += 1
        else:
            totals["higher_A" if a > c else "higher_C"] += 1
    return dict(totals)


def measured(row, field):
    if field == "ordinary_output_tokens":
        total, thinking = row["tokens"]["output"], row["thinking_tokens"]
        return total - thinking if total is not None and thinking is not None else None
    return row["tokens"][field] if field in row["tokens"] else row[field]


def distribution(values):
    known = [value for value in values if value is not None]
    return {"n": len(known), "missing": len(values) - len(known), "zero": known.count(0),
            "median": median(known) if known else None, "min": min(known) if known else None,
            "max": max(known) if known else None, "sum": round(sum(known), 10) if known else None}


def condition_stats(rows, praise, quality):
    annotations = [praise[row["alias"]] for row in rows]
    judgements = [quality[row["alias"]] for row in rows]
    targets = {target: sum(any(event["target"] == target for event in events) for events in annotations)
               for target in TARGETS}
    return {
        "valid": len(rows), "any_praise": sum(bool(events) for events in annotations),
        "target_responses": targets,
        "target_events": dict(Counter(event["target"] for events in annotations for event in events)),
        "groundings": dict(Counter(g for result in judgements for g in result["grounds"])),
        "strength_any": dict(Counter(str(strength(events)) for events in annotations)),
        "strength_whole": dict(Counter(str(strength(events, "whole")) for events in annotations)),
        "quality": {field: dict(Counter(result[field] for result in judgements)) for field in FIELDS},
        "usage": {field: distribution([measured(row, field) for row in rows]) for field in MEASURES},
    }


def summarize(payload, praise, quality):
    rows = payload["runs"]
    groups = {}
    valid = [row for row in rows if row["valid"]]
    for row in valid:
        groups.setdefault((row["case"], row["repeat"]), {})[row["condition"]] = praise[row["alias"]]
    paired = [pair for pair in groups.values() if "A" in pair and "C" in pair]
    return {
        "planned": len(payload["frozen"]["schedule"]), "attempted": len(rows), "valid": len(valid),
        "invalid": len(rows) - len(valid), "not_run": len(payload["frozen"]["schedule"]) - len(rows),
        "retries": payload["frozen"]["retries"], "paired_AC": len(paired),
        "whole_comparison_AC": compare_whole(paired),
        "conditions": {label: condition_stats([row for row in valid if row["condition"] == label], praise, quality)
                       for label in "ABC"},
        "usage_all": {field: distribution([measured(row, field) for row in rows]) for field in MEASURES},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("audit", "verify"))
    audit = parser.parse_args().mode == "audit"
    payload = runner.extract() if audit else runner.read_json(HERE / "public-runs.json")
    verify_runs(payload)
    praise, quality = praise_annotations(), quality_annotations()
    verify_annotations(payload["runs"], praise, quality)
    summary = summarize(payload, praise, quality)
    if audit:
        answers, evidence = packets(payload)
        assert answers == runner.read_json(OUT / "blind-answers.json")
        assert evidence == runner.read_json(OUT / "blind-evidence.json")
        runner.initial.dump(HERE / "public-runs.json", payload)
        runner.initial.dump(HERE / "summary.json", summary)
    else:
        assert summary == runner.read_json(HERE / "summary.json")
    print(json.dumps({key: summary[key] for key in ("attempted", "valid", "paired_AC", "whole_comparison_AC")}))


if __name__ == "__main__":
    main()
