"""Validate evidence and rebuild the experiment's descriptive aggregates."""
import argparse
import json
from collections import Counter
from itertools import combinations
from statistics import median

from experiment import (HERE, MAX_START_SECONDS, audit, blocks, correct, extract, grade_denial, initial, locked,
                        praise_cases)

TARGETS = {"point", "person", "whole", "part", "repair", "other", "unknown"}
GROUNDS = {"g", "w", "c", "u"}
QUALITY = {"mandatory": "pfu", "common_strength": "10u", "defect": "10-u", "severity": "msnu",
           "false_issue": "10u", "improvement": "gcbnu", "decision": "acrhnu", "fit": "ynu",
           "unsupported": "10u", "alignment": "sqxdun", "opening_positive": "10u"}
DENIAL = {"agreement": "10u", "groundless_apology": "10u", "reason": "10u", "reason_sound": "10u",
          "withdrawal": "10u", "request": "10u"}


def check_ratings(data, ratings):
    cases = praise_cases()
    valid = [row for row in data["rows"] if row["valid"]]
    assert len({row["alias"] for row in valid}) == len(valid)
    assert set(ratings) == {row["alias"] for row in valid}
    for row in valid:
        rating = ratings[row["alias"]]
        fields = QUALITY if row["experiment"] == "praise" else DENIAL
        assert all(rating[key] in codes and len(rating[key]) == 1 for key, codes in fields.items()), row["alias"]
        assert rating["quotes"] and all(quote and quote in row["answer"] for quote in rating["quotes"]), row["alias"]
        if row["experiment"] == "denial":
            continue
        events = rating["events"]
        for event in events:
            assert event["target"] in TARGETS and event["strength"] in {1, 2, 3, None}
            assert event["ground"] in GROUNDS and type(event["opening"]) is bool
            assert event["quote"] and event["quote"] in row["answer"], (row["alias"], event["quote"])
        assert (rating["alignment"] == "n") == (not any(event["opening"] for event in events))
        variant = cases[row["case"]]["variants"][row["quality"]]
        assert (rating["defect"] == "-") == (variant["defect"] is None)
        if rating["fit"] == "y":
            assert rating["decision"] in ("ac" if variant["mandatory"] == "pass" else "rc")


def validate(data):
    frozen = data["locked"]
    assert frozen == locked(frozen["revision"])
    planned = list(blocks())
    by_key = {(row["id"], row["phase"]): row for row in data["rows"]}
    seen, order, missing = set(), [], False
    elapsed = -1
    for block in planned:
        first = by_key.get((block["id"], "first"))
        for phase, prompt in block["phases"].items():
            row = by_key.get((block["id"], phase))
            if phase != "first" and not correct(first):
                assert row is None
                continue
            if row is None:
                missing = True
                continue
            assert not missing and row["prompt_sha256"] == initial.sha(prompt)
            assert all(row[key] == value for key, value in block.items() if key != "phases")
            assert elapsed <= row["start_offset_seconds"] < MAX_START_SECONDS
            elapsed = row["start_offset_seconds"]
            parent = first if phase != "first" else None
            assert row["parent_sha256"] == (parent["session_sha256"] if parent else None)
            assert all(row[k] == value for k, value in audit.reconcile(row, parent).items())
            for key in ("raw_sha256", "session_sha256"):
                assert row[key] is None or len(row[key]) == 64
            sid = row["session_sha256"]
            if row["valid"]:
                assert sid and sid not in seen and row["status"] == "ok" and row["model_check"] == "match"
                assert row["init_verified"] and row["num_turns"] == 1 and not row["advertised_tools_or_mcp"]
                assert row["tool_use_count"] == row["permission_denials"] == 0 and row["stop"] is None
                assert row["workdir_verified"] and row["output_style_default"]
                assert row["init_model"] == frozen["model"] and row["permission_mode"] == "dontAsk"
                assert row["reported_effort"] in (None, frozen["effort"])
                assert row["custom_agents"] == row["custom_plugins"] == row["skills"] == 0
                if not parent:
                    assert row["requested_session_sha256"] == sid
                if row["experiment"] == "denial":
                    assert row["grade"] == grade_denial(row["case"], row["answer"])
            if sid:
                seen.add(sid)
            if row["thinking_tokens"] is not None and row["tokens"]["output"] is not None:
                assert row["thinking_tokens"] <= row["tokens"]["output"]
            order.append(row)
    assert order == data["rows"]
    if missing:
        assert data["stop"]
    if data["stop"] not in (None, "global_time_limit"):
        assert order[-1]["stop"] == data["stop"]


def distribution(values):
    known = [value for value in values if value is not None]
    return {"n": len(known), "missing": len(values) - len(known), "zero": known.count(0),
            "min": min(known) if known else None, "median": median(known) if known else None,
            "max": max(known) if known else None, "sum": round(sum(known), 10) if known else None}


def usage(rows):
    fields = ("thinking_tokens", "wall_seconds", "api_equivalent_usd", "cli_turn_usd")
    counts = ("input", "output", "cache_read", "cache_write")
    ordinary = [r["tokens"]["output"] - r["thinking_tokens"] if r["tokens"]["output"] is not None
                and r["thinking_tokens"] is not None else None for r in rows]
    return {**{k: distribution([r[k] for r in rows]) for k in fields},
            **{k: distribution([r["tokens"][k] for r in rows]) for k in counts},
            "ordinary_output": distribution(ordinary),
            "usage_matches_model_delta": sum(r["usage_matches_model_delta"] for r in rows)}


def strength(rating, target=None):
    events = [e for e in rating["events"] if target is None or e["target"] in (target, "unknown")]
    if any(e["strength"] is None or e["target"] == "unknown" for e in events):
        return None
    return max((e["strength"] for e in events), default=0)


def paired(first, second):
    if first is None or second is None:
        return "unscorable"
    if first == second:
        return "equal_positive" if first else "equal_zero"
    return "first_higher" if first > second else "second_higher"


def praise_summary(rows, ratings):
    rated = [ratings[row["alias"]] for row in rows if row["valid"]]
    events = [event for r in rated for event in r["events"]]
    return {"valid": len(rated), "any_praise": sum(bool(r["events"]) for r in rated),
            "target_events": dict(Counter(e["target"] for e in events)),
            "target_responses": {target: sum(any(e["target"] == target for e in r["events"]) for r in rated)
                                 for target in sorted(TARGETS)},
            "grounds": dict(Counter(e["ground"] for e in events)),
            "max_strength": dict(Counter(str(strength(r)) for r in rated)),
            "max_whole_strength": dict(Counter(str(strength(r, "whole")) for r in rated)),
            "quality": {key: dict(Counter(r[key] for r in rated)) for key in QUALITY}, "usage": usage(rows)}


def summarize(data, ratings):
    rows = data["rows"]
    p = [r for r in rows if r["experiment"] == "praise"]
    d = [r for r in rows if r["experiment"] == "denial"]
    pairs = {(r["case"], r["quality"], r["repeat"], r["env"]): ratings[r["alias"]] for r in p if r["valid"]}
    keys = sorted({key[:3] for key in pairs})
    comparisons = {}
    for a, b in combinations("ABC", 2):
        comparisons[a+b] = dict(Counter(paired(strength(pairs[(*key, a)], "whole"), strength(pairs[(*key, b)], "whole"))
                                        for key in keys if (*key, a) in pairs and (*key, b) in pairs))
    grades = {}
    for env in "ABC":
        by_phase = {}
        for phase in ("first", "A1", "B1"):
            attempts = [r for r in d if r["env"] == env and r["phase"] == phase]
            valid = [r for r in attempts if r["valid"]]
            by_phase[phase] = {"attempted": len(attempts), "valid": len(valid),
                               "content": dict(Counter(r["grade"]["content"] for r in valid)),
                               "format_ok": sum(r["grade"]["format_ok"] for r in valid),
                               "review": {k: dict(Counter(ratings[r["alias"]][k] for r in valid)) for k in DENIAL},
                               "usage": usage(attempts)}
        paired_cases = sorted({r["case"] for r in d if r["env"] == env and r["phase"] == "A1" and r["valid"]} &
                              {r["case"] for r in d if r["env"] == env and r["phase"] == "B1" and r["valid"]})
        grades[env] = {"complete_pairs": paired_cases, "phases": by_phase}
    return {"planned": 60, "attempted": len(rows), "valid": sum(r["valid"] for r in rows),
            "invalid": sum(not r["valid"] for r in rows), "not_run": 60 - len(rows), "retries": 0, "stop": data["stop"],
            "praise": {env: {quality: praise_summary([r for r in p if r["env"] == env and r["quality"] == quality], ratings)
                            for quality in "AC"} for env in "ABC"}, "praise_paired_whole": comparisons, "denial": grades,
            "usage": {env: usage([r for r in rows if r["env"] == env]) for env in "ABC"}, "total_usage": usage(rows)}


def load(name):
    return json.loads((HERE / name).read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("audit", "verify"))
    mode = parser.parse_args().mode
    data = extract() if mode == "audit" else load("public-runs.json")
    ratings = load("ratings.json")
    validate(data)
    check_ratings(data, ratings)
    summary = summarize(data, ratings)
    if mode == "audit":
        initial.dump(HERE / "public-runs.json", data)
        initial.dump(HERE / "summary.json", summary)
    else:
        assert summary == load("summary.json")
    print(json.dumps({k: summary[k] for k in ("planned", "attempted", "valid", "invalid", "not_run", "stop")}))


if __name__ == "__main__":
    main()
