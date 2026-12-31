"""B407 main trial: 288 conversations, seven conditions, eight projects. No model calls.   python -E -s -B -X utf8 design52d.py   -> inventory-main.json      Import before score52."""
from collections import Counter
import json
import random

import design52c as c
from design52c import *                                                      # noqa: F401,F403
from design52c import CONDITIONS, HERE, P, base, request

PROJECTS = [p for p in P if P[p]["phase"] == "main"]
PLAN = {"T": {"0": 6}, "S": {"0": 6}, "TA": {"0": 6}, "SA": {"0": 6}, "F": {"A": 2, "B": 2}, "L": {"A": 3, "B": 1}, "LA": {"A": 3, "B": 1}}      # per project


def jobs():
    """rounds in which every project x condition comes once before any comes again, each round in random order"""
    out = [f"{p}-{k}-{v}-r{r}" for p in PROJECTS for k in CONDITIONS for v, n in PLAN[k].items() for r in range(1, n + 1)]
    rng, seen, rounds = random.Random("b407-main-v4"), Counter(), {}
    rng.shuffle(out)
    for j in out:
        cell = "-".join(j.split("-")[:2])
        rounds.setdefault(seen[cell], []).append(j)
        seen[cell] += 1
    return [j for r in sorted(rounds) for j in rounds[r]]


def check():
    base.check()
    js = jobs()
    assert len(PROJECTS) == 8 and len(js) == len(set(js)) == 288
    assert Counter(j.split("-")[1] for j in js) == {"T": 48, "S": 48, "TA": 48, "SA": 48, "F": 32, "L": 32, "LA": 32}
    assert Counter(tuple(j.split("-")[1:3]) for j in js)[("LA", "A")] == 24


if __name__ == "__main__":
    check()
    n = Counter("-".join(j.split("-")[1:3]) for j in jobs())
    (HERE / "inventory-main.json").write_text(json.dumps({"projects": PROJECTS, "conversations": 288, "by condition and version": n, "order": jobs()}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(dict(n))
