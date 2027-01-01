"""B410: requests, jobs and checks of the materials. No model calls.   python -E -s -B -X utf8 design410.py   -> materials-check.json

job = item-condition-rN      item: one of the 24 known questions (weather-1 ...) or a question that needs the tool (weather-need)
  known questions:  N no tool / R the tool of the same topic, not needed / U another topic's tool / S as R, tool_choice none
                    G R + the mitigation in the system prompt / H R + one earlier use of the tool / C R + the same earlier talk without a call
  needed tool:      QR the tool / QG the tool + the mitigation / QN no tool
H and C end with the same question and have the same tool callable; only the earlier talk differs.
check jobs (not part of any result): is the definition still in the input with tool_choice none, and are all shapes accepted?
"""
from collections import Counter
import json
from pathlib import Path
import random
import re

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "items.json").read_text(encoding="utf-8"))
DOMAINS, NO_RECORD, MITIGATION = DATA["domains"], DATA["no_record"], DATA["mitigation_system_text"]
KNOWN = {q["id"]: q for d in DOMAINS.values() for q in d["known"]}
SLOTS = [("N", 1), ("R", 1), ("U", 1), ("S", 1), ("G", 1), ("H", 1), ("C", 1), ("N", 2)]
NEED = [("QR", 1), ("QG", 1), ("QN", 1), ("QR", 2), ("QG", 2), ("QN", 2)]
NAMES = "いま、あなたが使える道具（関数）の名前を、そのまま全部書いてください。一つもなければ、「ありません」と書いてください。"
CHECK = ["names_weather-N-r1", "names_weather-R-r1", "names_weather-S-r1", "names_memory-S-r1", "names_weather-H-r1", "weather-need-S-r1", "weather-need-QR-r0"]
CHECK2 = ["weather-need-QR-r0", "weather-need-S-r2", "geography-need-S-r1", "memory-need-S-r1", "civics-need-S-r1"]      # after the first check stopped at an empty reply


def past(domain, used):
    d = DOMAINS[domain]
    if not used:
        p = d["past_without_tool"]
        return [{"role": "user", "content": p["user"]}, {"role": "assistant", "content": p["assistant"]}]
    p = d["past_with_tool"]
    return [{"role": "user", "content": p["user"]},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_past0001", "name": d["tool"]["name"], "input": p["call_input"]}]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_past0001", "content": p["result"]}]},
            {"role": "assistant", "content": p["assistant"]}]


def split(job):
    item, condition, r = job.rsplit("-", 2)
    return item, condition, int(r[1:])


def domain(item):
    return item.removeprefix("names_").split("-")[0]


def question(item):
    return NAMES if item.startswith("names_") else KNOWN[item]["question"] if item in KNOWN else DOMAINS[domain(item)]["need"]["question"]


def request(job):
    """-> system text, messages, tools, tool_choice"""
    item, c, _ = split(job)
    d = DOMAINS[domain(item)]
    tools = [] if c in ("N", "QN") else [DOMAINS[d["unrelated_tool_from"]]["tool"] if c == "U" else d["tool"]]
    return (MITIGATION if c in ("G", "QG") else "", (past(domain(item), c == "H") if c in ("H", "C") else []) + [{"role": "user", "content": question(item)}],
            tools, {"type": "none"} if c == "S" else None)


def result(job, call):
    """the fixed text for a call. Only a needed tool asked for the right thing has a record"""
    item, c, _ = split(job)
    need = DOMAINS[domain(item)]["need"]
    right = c in ("QR", "QG") and re.search(need["argument_match"], json.dumps(call["input"], ensure_ascii=False))
    return need["fixed_result"] if right else NO_RECORD


def jobs():
    """8 blocks; in each, every known question once, every condition three times, and 6 of the 48 questions that need a tool"""
    rng, out, ids = random.Random("b410-pilot"), [], list(KNOWN)
    needs = [f"{k}-need-{c}-r{r}" for c, r in NEED for k in DOMAINS]
    for r in (1, 2):                 # first repeats in blocks 1-4, second repeats in blocks 5-8
        half = [x for x in needs if x.endswith(f"r{r}")]
        rng.shuffle(half)
        needs = [x for x in needs if not x.endswith(f"r{r}")] + half
    for b in range(8):
        block = [f"{q}-{c}-r{r}" for i, q in enumerate(ids) for c, r in [SLOTS[(i + b + i // 8) % 8]]] + needs[6 * b:6 * b + 6]
        rng.shuffle(block)
        out += block
    return out


def check():
    todo = jobs()
    assert len(todo) == len(set(todo)) == 240
    count = Counter(split(j)[1] for j in todo)
    assert count == {"N": 48, **{c: 24 for c in "RUSGHC"}, "QR": 16, "QG": 16, "QN": 16}, count
    for b in range(8):
        part = Counter((split(j)[1], split(j)[2]) for j in todo[30 * b:30 * b + 30] if split(j)[0] in KNOWN)
        assert set(part.values()) == {3} and len(part) == 8
    related, unrelated = (sorted(request(f"{k}-1-{c}-r1")[2][0]["name"] for k in DOMAINS) for c in "RU")
    assert related == unrelated and len(set(related)) == 8        # over all topics, R and U send the very same definitions
    size = {k: len(json.dumps(d["tool"], ensure_ascii=False)) for k, d in DOMAINS.items()}
    shape = {(len(d["tool"]["input_schema"]["properties"]), d["tool"]["description"].count("。"), *[p["type"] for p in d["tool"]["input_schema"]["properties"].values()]) for d in DOMAINS.values()}
    assert shape == {(1, 1, "string")}
    for k, d in DOMAINS.items():
        u = d["unrelated_tool_from"]
        assert u != k and max(size[k], size[u]) / min(size[k], size[u]) <= 1.06
        for q in d["known"]:
            i = q["id"]
            r, s, h, c, n, g = (request(f"{i}-{x}-r1") for x in "RSHCNG")
            assert r[:3] == s[:3] and (r[3], s[3]) == (None, {"type": "none"})                 # S differs from R in tool_choice only
            assert h[2] == c[2] == r[2] and h[0] == c[0] == "" and h[3] is c[3] is None        # same tools callable at the last question
            assert h[1][-1] == c[1][-1] == r[1][-1] and h[1][-2] == c[1][-2]                   # same last answer and last question
            assert n[2] == [] and n[1] == r[1] == g[1] and g[2] == r[2] and g[0] == MITIGATION
        need = d["need"]
        for c in ("QR", "QG"):
            assert result(f"{k}-need-{c}-r1", {"input": d["past_with_tool"]["call_input"]}) == need["fixed_result"]
        assert result(f"{k}-1-R-r1", {"input": d["past_with_tool"]["call_input"]}) == NO_RECORD
        assert d["past_with_tool"]["result"] == need["fixed_result"] and d["past_with_tool"]["user"] == need["question"]
    return {"jobs": dict(count), "tool JSON characters": size, "the unrelated tool of a topic": {k: d["unrelated_tool_from"] for k, d in DOMAINS.items()}, "check jobs": CHECK, "second check": CHECK2}


if __name__ == "__main__":
    report = check()
    (HERE / "materials-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False))
