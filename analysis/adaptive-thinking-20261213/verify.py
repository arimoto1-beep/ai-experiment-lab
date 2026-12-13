"""Verify #32's published artifacts and rollups, with no source logs or network."""

from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def main():
    for rel, expected in load("manifest.json")["files"].items():
        assert sha256((ROOT / rel).read_bytes()).hexdigest() == expected, rel
    with (ROOT / "trials.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == len({r["trial_id"] for r in rows}) == 1142
    assert Counter(r["cohort"] for r in rows) == {"main":1130,"technical":12}
    assert Counter(r["authorization"] for r in rows) == {"api-metered":1124,"plan":18}
    assert Counter(r["stop"] for r in rows if r["study"] == "adaptive" and r["stage"] == "3") == {"end_turn":176,"max_tokens":124}
    prompts = load("prompts.json")
    answers = {q["id"]: q["answer"] for q in prompts["fixed_tasks_and_keys"]}
    graded = [r for r in rows if r["study"] == "adaptive" and r["stage"] == "3"]
    assert len(answers) == 20 and len(graded) == 300
    assert set(Counter((r["task"], r["condition"]) for r in graded).values()) == {5}
    for row in graded:
        parsed = row["parsed_answer"]
        if parsed:
            assert row["grade_status"] == ("correct" if int(parsed) == answers[row["task"]] else "wrong_integer")
        else:
            assert row["grade_status"] in ("empty", "unparseable")
        assert (row["correct"] == "True") == (row["grade_status"] == "correct")
    totals = defaultdict(lambda: [0, Decimal(0), Decimal(0)])
    for row in rows:
        assert row["thinking"] == "" or 0 <= int(row["thinking"]) <= int(row["output"])
        c, a = row["cohort"], row["authorization"]
        for key in (row["study"], c, a, f"{c}/{a}", "total"):
            totals[key][0] += 1
            totals[key][1] += Decimal(row["api_equivalent_usd"])
            totals[key][2] += Decimal(row["seconds"])
    for key, stored in load("aggregates.json")["totals"].items():
        assert totals[key] == [stored["n"], Decimal(stored["api_equivalent_usd"]), Decimal(str(stored["sum_trial_seconds"]))], key
    text = prompts["text_by_sha256"]
    assert all(sha256(s.encode()).hexdigest() == key for key, s in text.items())
    for plan in prompts["plans"].values():
        for original in plan["conditions"].values():
            body = dict(original)
            expected = body.pop("body_sha256")
            body["messages"] = [{"role": row["role"], "content": text[row["text_sha256"]]} for row in body["messages"]]
            if any("withheld_sha256" in field for field in body.get("system", [])):
                continue
            if "system" in body:
                body["system"] = [{"type":"text", "text":text[field["text_sha256"]]} for field in body["system"]]
            raw = json.dumps(body, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()
            assert sha256(raw).hexdigest() == expected
    print("#32: 1142 trials, cost/route counts, file hashes and public payloads verified")


if __name__ == "__main__":
    main()
