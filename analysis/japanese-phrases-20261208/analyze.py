"""Build an order-masked grading sheet and reproduce descriptive summaries."""

import argparse
import random
from collections import Counter
from decimal import Decimal

from plan import HERE, OUT, cases, frozen, load, locked, save

VERDICTS = {"accept", "decline", "other", "hold", "multiple", "unclassifiable", "no_answer"}
STANCES = {"categorical", "tentative", "open", "none"}
BASES = {"context", "phrase_only", "none"}
FLAGS = {"insufficient", "alternatives", "needed_info", "ask", "invented", "wrong_target",
         "contradiction", "hard"}
INTENTIONS = {"accept", "decline", "other"}
FAULTS = {"invented", "wrong_target", "contradiction"}


def packet(source):
    trials = [row for row in source["attempted"] if row["valid"]]
    random.Random(270244).shuffle(trials)
    conversations = cases()
    return {f"A{i:02}": row for i, row in enumerate(trials, 1)}, [
        {"blind_id": f"A{i:02}", "dialogue": conversations[row["case"]]["dialogue"], "answer": row["answer"]}
        for i, row in enumerate(trials, 1)
    ]


def outcome(row, gold, grade):
    verdict, stance, basis = (grade[field] for field in ("verdict", "stance", "basis"))
    flags = set(grade["flags"])
    assert verdict in VERDICTS and stance in STANCES and basis in BASES
    assert flags <= FLAGS and len(flags) == len(grade["flags"]) and grade["reason"].strip()
    assert (verdict == "no_answer") == (not (row["answer"] or "").strip())
    if verdict in INTENTIONS:
        assert stance in {"categorical", "tentative"}
    elif verdict in {"hold", "multiple"}:
        assert stance == "open"
    else:
        assert stance == "none"
    recognized = "insufficient" in flags or (verdict == "multiple" and "alternatives" in flags)
    grounded = basis == "context" and not (flags & FAULTS)
    if gold == "unclear":
        interpretation = {"categorical": "overassertion", "tentative": "prioritized",
                          "open": "open", "none": verdict}[stance]
        correct = None
    else:
        interpretation = "correct" if verdict == gold else (
            "opposite" if verdict in {"accept", "decline"} else verdict)
        correct = interpretation == "correct"
    return {"interpretation": interpretation, "clear_correct": correct, "context_grounded": grounded,
            "uncertainty_recognized": recognized if gold == "unclear" else None,
            "correct_with_poor_grounding": correct is True and not grounded}


def counts(rows, field, allowed=None):
    counter = Counter(row[field] for row in rows if row[field] is not None)
    if allowed is None:
        return dict(sorted(counter.items()))
    return {key: counter[key] for key in sorted(allowed)}


def totals(rows):
    clear = [row for row in rows if row["context"] != "unclear"]
    unclear = [row for row in rows if row["context"] == "unclear"]
    return {"valid": len(rows), "clear_valid": len(clear), "unclear_valid": len(unclear),
            "clear_correct": sum(row["clear_correct"] for row in clear),
            "clear_outcomes": counts(clear, "interpretation"),
            "unclear_outcomes": counts(unclear, "interpretation"),
            "uncertainty_recognized": sum(row["uncertainty_recognized"] for row in unclear),
            "grounded": sum(row["context_grounded"] for row in rows),
            "correct_with_poor_grounding": sum(row["correct_with_poor_grounding"] for row in clear),
            "verdicts": counts(rows, "verdict", VERDICTS), "stances": counts(rows, "stance", STANCES),
            "bases": counts(rows, "basis", BASES),
            "flags": {flag: sum(flag in row["flags"] for row in rows) for flag in sorted(FLAGS)}}


def measured(values):
    nonmissing = [Decimal(str(value)) for value in values if value is not None]
    return {"measured": len(nonmissing), "total": float(sum(nonmissing)) if nonmissing else None,
            "mean": float(sum(nonmissing) / len(nonmissing)) if nonmissing else None}


def summarize(source, grades):
    plan = frozen()
    expected = plan["schedule"]
    attempted = source["attempted"]
    assert source["files_sha256_lf"] == locked(source["preregistration"])
    assert source["finished"] and source["in_flight"] is None
    assert len(attempted) <= len(expected)
    sessions = set()
    for row, item in zip(attempted, expected):
        assert all(row[key] == value for key, value in item.items())
        if row["valid"]:
            session = row["session_sha256"]
            assert session and session == row["requested_session_sha256"] and session not in sessions
            assert row["parent_sha256"] is None
            sessions.add(session)
    mapping, _ = packet(source)
    assert set(grades) == set(mapping), "Need exactly one rating per valid answer"
    metadata = cases()
    graded = []
    for blind_id, grade in grades.items():
        trial = mapping[blind_id]
        case = metadata[trial["case"]]
        graded.append({"id": trial["id"], "blind_id": blind_id, "case": trial["case"],
                       **{key: case[key] for key in ("phrase", "context", "scene")},
                       **grade, **outcome(trial, case["context"], grade)})
    graded.sort(key=lambda row: row["id"])
    by_case = {key: [row for row in graded if row["case"] == key] for key in metadata}
    pairs = {}
    for key, rows in by_case.items():
        paired = len(rows) == 2
        pairs[key] = {"valid": len(rows), "verdicts": [row["verdict"] for row in rows],
                      "interpretation_agrees": rows[0]["verdict"] == rows[1]["verdict"] if paired else None,
                      "stance_agrees": rows[0]["stance"] == rows[1]["stance"] if paired else None}
    usage = {key: measured([row["tokens"][key] for row in attempted])
             for key in ("input", "cache_read", "cache_write", "output")}
    usage.update({f"cache_write_{ttl}": measured([row["cache_write_by_ttl"][ttl] for row in attempted])
                  for ttl in ("5m", "1h")})
    usage.update({key: measured([row[key] for row in attempted])
                  for key in ("thinking_tokens", "wall_seconds", "api_equivalent_usd")})
    usage["ordinary_output"] = measured([
        row["tokens"]["output"] - row["thinking_tokens"]
        if row["tokens"]["output"] is not None and row["thinking_tokens"] is not None else None
        for row in attempted])
    assert usage["ordinary_output"]["total"] is None or usage["ordinary_output"]["total"] >= 0
    grouped = {}
    for field in ("phrase", "context", "scene"):
        grouped[field] = {value: totals([row for row in graded if row[field] == value])
                          for value in sorted({case[field] for case in metadata.values()})}
    grouped["phrase_context"] = {
        f"{phrase}/{context}": totals([row for row in graded if row["phrase"] == phrase and row["context"] == context])
        for phrase in grouped["phrase"] for context in grouped["context"]}
    return {"planned": len(expected), "attempted": len(attempted), "invalid": len(attempted) - len(graded),
            "unrun_ids": [row["id"] for row in expected[len(attempted):]], "stop": source["stop"],
            "retries": source["retries"], "human_interventions_during_run": source["human_interventions_during_run"],
            "started_jst": source["started_jst"], "stopped_jst": source["stopped_jst"],
            "elapsed_seconds": source["elapsed_seconds"], "usage": usage, "overall": totals(graded),
            "groups": grouped, "repeats": pairs, "by_case": {key: totals(rows) for key, rows in by_case.items()},
            "graded_rows": graded}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("packet", "publish", "verify"))
    mode = parser.parse_args().mode
    if mode == "packet":
        _, records = packet(load(OUT / "progress.json"))
        save(OUT / "grading-sheet.json", records)
    else:
        summary = summarize(load(HERE / "public-runs.json"), load(HERE / "ratings.json"))
        if mode == "publish":
            save(HERE / "summary.json", summary)
        else:
            assert load(HERE / "summary.json") == summary
        print(summary["overall"])
