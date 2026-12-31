"""B407: the registered test and what it can find. No model calls.   python -E -s -B -X utf8 power52.py   -> power-check.json
Test: exact conditional test of the difference between two conditions, with the project as the stratum (sum of hypergeometric counts; two-sided by probability)."""
from functools import lru_cache
import json
from math import comb, exp, log
from pathlib import Path
import random

PROJECTS, N, COMPARISONS = 8, 6, 4


@lru_cache(None)
def strata(ks, n1, n2):
    dist = {0: 1.0}
    for k in ks:
        new = {}
        for x in range(max(0, k - n2), min(k, n1) + 1):
            w = comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)
            for s, q in dist.items():
                new[s + x] = new.get(s + x, 0) + q * w
        dist = new
    return dist


def p_value(a, b, n1=N, n2=N):
    """a, b: events per project in the two conditions"""
    dist = strata(tuple(sorted(x + y for x, y in zip(a, b))), n1, n2)
    at = dist[sum(a)]
    return min(1.0, sum(q for q in dist.values() if q <= at * (1 + 1e-9)))


def logistic(p, shift):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return 1 / (1 + exp(-(log(p / (1 - p)) + shift)))


def power(p1, p2, sd, sims=2000, projects=PROJECTS, n=N):
    rng, found = random.Random(f"{p1}-{p2}-{sd}"), 0
    for _ in range(sims):
        a, b = [], []
        for _ in range(projects):
            z = rng.gauss(0, sd)
            a.append(sum(rng.random() < logistic(p1, z) for _ in range(n)))
            b.append(sum(rng.random() < logistic(p2, z) for _ in range(n)))
        found += p_value(a, b, n, n) < 0.05 / COMPARISONS and abs(sum(a) - sum(b)) / (projects * n) >= 0.2
    return round(found / sims, 2)


PAIRS = ((.9, .6), (.9, .5), (.8, .5), (.8, .4), (.7, .4), (.7, .3), (.6, .3), (.6, .2), (.5, .2), (.5, .15), (.5, .1), (.3, .05), (.2, 0), (.3, .3))


def row(pair):
    return f"{pair[0]:.0%} vs {pair[1]:.0%}", {f"{PROJECTS * n} per condition": power(*pair, 1, n=n) for n in (3, 6, 8)}


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(4) as pool:
        rows = dict(pool.map(row, PAIRS))
    out = {"projects": PROJECTS, "alpha at the strictest Holm step": 0.05 / COMPARISONS, "a difference of 20 points is also required": True, "project spread (SD, logit)": 1, "simulations": 2000, "power": rows}
    (Path(__file__).resolve().parent / "power-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False))
