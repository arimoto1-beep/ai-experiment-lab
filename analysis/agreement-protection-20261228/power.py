"""B370: which differences would the planned calls find? Simulation only.   python -E -s -B -X utf8 power.py   -> power.json
Rule: three topics, 10 calls per topic and condition. Two-sided exact test within topics (labels swapped inside each topic), Holm over six
comparisons, and a pooled difference of 20 points or more. Power is given for the first (strictest, p < 0.05/6) and the last step (p < 0.05)."""
from functools import lru_cache
import json
from math import comb
from pathlib import Path
import random


@lru_cache(None)
def dist(totals, n):
    out = {0: 1.0}
    for t in totals:
        step = {k: comb(n, k) * comb(n, t - k) / comb(2 * n, t) for k in range(max(0, t - n), min(n, t) + 1)}
        new = {}
        for s, w in out.items():
            for k, v in step.items():
                new[s + k] = new.get(s + k, 0) + w * v
        out = new
    return out


def p_value(a, b, n):     # successes per topic in both arms
    d = dist(tuple(sorted(x + y for x, y in zip(a, b))), n)
    seen = d[sum(b)]
    return min(1.0, sum(w for w in d.values() if w <= seen * (1 + 1e-9)))


def power(low, high, n=10, runs=4000, rng=random.Random(370)):
    draw, hit = (lambda p: sum(rng.random() < p for _ in range(n))), [0, 0]
    for _ in range(runs):
        a, b = [draw(p) for p in low], [draw(p) for p in high]
        if abs(sum(b) - sum(a)) / (n * len(a)) >= .2 - 1e-9:
            p = p_value(a, b, n)
            hit = [hit[0] + (p < .05 / 6), hit[1] + (p < .05)]
    return [round(h / runs, 2) for h in hit]


if __name__ == "__main__":
    cases = {"no difference, 50%": ([.5] * 3, [.5] * 3), "no difference, 5%": ([.05] * 3, [.05] * 3), "all topics 5% -> 25%": ([.05] * 3, [.25] * 3), "all topics 5% -> 40%": ([.05] * 3, [.4] * 3),
             "all topics 5% -> 60%": ([.05] * 3, [.6] * 3), "all topics 30% -> 60%": ([.3] * 3, [.6] * 3), "all topics 50% -> 90%": ([.5] * 3, [.9] * 3), "one topic only 5% -> 95%": ([.05] * 3, [.95, .05, .05]),
             "opposite directions": ([.1, .9, .5], [.9, .1, .5])}
    out = {"three topics x 10": {k: power(*v) for k, v in cases.items()}, "two topics x 10": {k: power(v[0][:2], v[1][:2]) for k, v in cases.items() if k.startswith("all")},
           "95% lower bound when all of n are kept": {n: round(.05 ** (1 / n), 3) for n in (10, 15, 30)}}
    (Path(__file__).parent / "power.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
