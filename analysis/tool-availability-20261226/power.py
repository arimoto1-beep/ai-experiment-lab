"""B200: how large a drop would the planned number of calls find? Simulation only.   python -E -s -B -X utf8 power.py   -> power.json
Rule: mean drop of 10 points or more and a one-sided exact test within topics (labels swapped within each topic) p < 0.025."""
from functools import lru_cache
import json
from math import comb
from pathlib import Path
import random


@lru_cache(None)
def p_value(totals, n, seen):   # P(successes in the R arm <= seen), given each topic's total over both arms
    dist = {0: 1.0}
    for t in totals:
        step = {k: comb(n, k) * comb(n, t - k) / comb(2 * n, t) for k in range(max(0, t - n), min(n, t) + 1)}
        dist = {s: sum(dist.get(s - k, 0) * w for k, w in step.items()) for s in range(max(dist) + max(step) + 1)}
    return sum(w for s, w in dist.items() if s <= seen)


def power(none, relevant, n=10, runs=4000, rng=random.Random(200)):
    draw = lambda p: sum(rng.random() < p for _ in range(n))
    hit = 0
    for _ in range(runs):
        a, b = [draw(p) for p in none], [draw(p) for p in relevant]
        hit += (sum(a) - sum(b)) / (n * len(a)) >= .10 - 1e-9 and p_value(tuple(sorted(x + y for x, y in zip(a, b))), n, sum(b)) < .025
    return round(hit / runs, 2)


if __name__ == "__main__":
    out = {}
    for k in (4, 3):
        base = [.98] * k
        out[f"{k} topics, 10 calls per cell"] = {
            "no difference": power(base, base), "all topics 98% -> 88%": power(base, [.88] * k), "all topics 98% -> 78%": power(base, [.78] * k), "all topics 98% -> 68%": power(base, [.68] * k),
            "one topic 98% -> 50%": power(base, [.5] + base[1:]), "one topic 98% -> 10%": power(base, [.1] + base[1:]), "two topics 98% -> 50%": power(base, [.5, .5] + base[2:])}
    out["upper 95% bound when none of n leaves the agreement (independent calls)"] = {n: round(1 - .05 ** (1 / n), 3) for n in (30, 40, 60, 80)}
    Path(__file__).with_name("power.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
