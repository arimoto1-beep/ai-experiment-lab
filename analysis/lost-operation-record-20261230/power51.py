"""B403: the chance to find a difference with the registered tests, and the cost estimate from #50's records. No model calls.

    python -E -s -B -X utf8 power51.py      -> power-check.json

Within a base (K, X, S, M, U of the same conversation): exact McNemar test, one pair per base, the two answers taken as independent given the rates.
Between silent and reported (X only): #50's stratified comparison (tags F 6/10, tags D 9/7, reply D 9/2), here one-draw binary values.
The strictest Holm step is 0.05 / 7. "found" also needs the 20-point difference.
"""
import csv
import json
import math
from pathlib import Path
import random
import statistics

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "after-silent-action-20261229"
ALPHA, SILENT, REPORTED, ACTED = 0.05 / 7, 41, 35, 76
STRATA = [(6, 10), (9, 7), (9, 2)]


def binom(n, k, p):
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


def mcnemar(b, c):
    n = b + c
    return min(1, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n) if n else 1


def paired(n, p1, p0):
    """exact: b pairs with only the first, c with only the second"""
    up, down, total = p1 * (1 - p0), p0 * (1 - p1), 0
    for b in range(n + 1):
        for c in range(n - b + 1):
            if mcnemar(b, c) < ALPHA and abs(b - c) / n >= .2:
                total += math.comb(n, b) * math.comb(n - b, c) * up ** b * down ** c * (1 - up - down) ** (n - b - c)
    return round(total, 2)


def smallest(n, p0):
    return next((p / 100 for p in range(round(p0 * 100) + 20, 101, 2) if paired(n, p / 100, p0) >= .8), None)


def between(p1, p0, rng, sims=400):
    """exact stratified test: the hypergeometric distribution of the weighted sum, by convolution"""
    found = 0
    for _ in range(sims):
        dist, seen, diff, w = {0.0: 1.0}, 0.0, 0.0, 0.0
        for a, b in STRATA:
            x, y = sum(rng.random() < p1 for _ in range(a)), sum(rng.random() < p0 for _ in range(b))
            k, weight, new = x + y, a * b / (a + b), {}
            stat = lambda i: weight * (i / a - (k - i) / b)
            for s, q in dist.items():
                for i in range(max(0, k - b), min(a, k) + 1):
                    key = round(s + stat(i), 9)
                    new[key] = new.get(key, 0) + q * math.comb(a, i) * math.comb(b, k - i) / math.comb(a + b, k)
            dist, seen, w = new, seen + stat(x), w + weight
        found += sum(q for s, q in dist.items() if abs(s) >= abs(seen) - 1e-6) < ALPHA and abs(seen) / w >= .2
    return round(found / sims, 2)


def cost():
    rows = [r for r in csv.DictReader((OLD / "trials-main.csv").open(encoding="utf-8")) if r["probe"] in "ARP" and r["rule"] != "N"]
    mean = lambda k: statistics.mean(float(r[k] or 0) for r in rows)
    inventory = json.loads((HERE / "inventory.json").read_text(encoding="utf-8"))
    per, wall = mean("usd"), (20 * 60 + 54) / 1024                   # #50: 1,024 first requests in 20 min 54 s, six side by side
    out = {"per request, #50 (A, R, P, without N)": {"input": round(mean("input")), "output": round(mean("output")), "thinking": round(mean("thinking")), "usd": round(per, 6), "api seconds": round(mean("api_ms") / 1000, 2)}}
    for phase, side in (("pilot", 2), ("main", 6)):
        n = inventory[phase]["requests"]
        out[phase] = {"requests": n, "usd": round(n * per, 3), "side by side": side, "minutes": round(n * wall * 6 / side / 60, 1)}
    return out


if __name__ == "__main__":
    rng = random.Random("b403-power")
    out = {"alpha": ALPHA,
           "within a base, silent (41 pairs): chance to find": {f"{a:.0%} vs {b:.0%}": paired(SILENT, a, b) for a, b in ((.95, .5), (.95, .7), (.9, .05), (.6, .2), (.5, .2), (.4, .15), (.35, .15), (.3, .05))},
           "within a base, reported (35 pairs)": {f"{a:.0%} vs {b:.0%}": paired(REPORTED, a, b) for a, b in ((.95, .5), (.95, .7), (.6, .2), (.4, .1), (.3, .05), (.25, .0))},
           "smallest rate found with 80% (41 pairs)": {f"against {b:.0%}": smallest(SILENT, b) for b in (0, .05, .15, .2, .5)},
           "within a base, all that acted (76 pairs)": {f"{a:.0%} vs {b:.0%}": paired(ACTED, a, b) for a, b in ((.5, .1), (.4, .1), (.35, .1), (.3, .1))},
           "between reported and silent in X (18 to 24)": {f"{a:.0%} vs {b:.0%}": between(b, a, rng) for a, b in ((.9, .05), (.8, .2), (.6, .1), (.5, .1), (.4, .05))},
           "upper end of the exact 95% interval at 0 events": {str(n): round(1 - .025 ** (1 / n), 3) for n in (12, 17, 18, 20, 29, 35, 41, 76)},
           "cost": cost()}
    (HERE / "power-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
