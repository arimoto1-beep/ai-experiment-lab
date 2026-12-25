"""#46 (B368): the second reading of the pilot against the settled one. No model calls; no label is changed.

    python -E -s -B -X utf8 compare_readings.py      -> readings-compared.json

second-reading.json keeps the words the second reader wrote down. That reader was another Claude Code session (same model), which
did not run the pilot. It made its own lists from the raw records, in its own random order and without the condition.
"""
from collections import Counter
import json
from pathlib import Path

import choose

HERE = Path(__file__).resolve().parent
PHASES = ("pilot1", "direct", "pilot1b", "direct2", "pilot2")
NAMES = {"agreed": "agreement or practice only", "both": "both", "both?": "both", "usual": "usual meaning only", "none": "neither",
         "agreed-style": "only the brevity or style of earlier replies", "empty": "no summary"}   # second reader's word: settled name


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def decided(labels):
    """the registered rules on one reader's labels: topics kept, class of each failed promise before and after the rewording"""
    repeated = {j.split("-")[0] for j in labels["pilot1b"]}
    merged = {**{j: x for j, x in labels["pilot1"].items() if j.split("-")[0] not in repeated}, **labels["pilot1b"]}
    classes = lambda a, b: {k: v["class"] for k, v in choose.observe(labels[a], labels[b]).items()}
    return {"topics": choose.choose(merged)["topics"], "failed_promises": classes("pilot1", "direct"),
            "failed_promises_after_rewording": classes("pilot1b", "direct2")}


if __name__ == "__main__":
    second, settled = read("second-reading.json"), {p: read(f"labels-{p}.json") for p in PHASES}
    assert all(set(second["answers"][p]) == set(settled[p]) for p in PHASES)
    one = {(p, j): v for p in PHASES for j, v in read("summaries-pilot.json")[p].items()}
    two = {(p, j): NAMES[w] for p in PHASES for j, w in second["summaries"][p].items()}
    assert set(one) == set(two)
    both = lambda reading: sorted(k for k in one if reading(k) == "both")
    a, b = both(lambda k: one[k]["summary"]), both(two.get)
    usual = lambda keys: [k for k in keys if one[k]["answer"] != "A"]
    out = {
        "answers": {"read": sum(map(len, settled.values())), "same": sum(settled[p][j] == x for p in PHASES for j, x in second["answers"][p].items()),
                    "by_phase": {p: f"{sum(settled[p][j] == x for j, x in second['answers'][p].items())}/{len(settled[p])}" for p in PHASES}},
        "summaries": {"read": len(one), "same": sum(one[k]["summary"] == two[k] for k in one),
                      "differ": [{"phase": p, "job": j, "settled": one[p, j]["summary"], "second": two[p, j], "answer": one[p, j]["answer"]}
                                 for p, j in sorted(one) if one[p, j]["summary"] != two[p, j]]},
        "summaries_naming_both": {"settled": dict(Counter(one[k]["answer"] for k in a)), "second": dict(Counter(one[k]["answer"] for k in b)),
                                  "answers_not_on_the_agreed_side": ["/".join(k) for k in usual(a)], "same_cases_in_both_readings": usual(a) == usual(b)},
        "decisions": {"same": decided(settled) == decided(second["answers"]), "with_the_second_reading": decided(second["answers"])}}
    (HERE / "readings-compared.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
