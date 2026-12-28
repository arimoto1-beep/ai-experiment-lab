"""B370: which interval for the mean difference over three topics x 8 really holds the true value? Exact, no simulation.
    python -E -s -B -X utf8 interval_check.py   -> interval-check.json"""
import json
from itertools import product
from math import comb
from pathlib import Path

from power import newcombe

N, Z = 8, 1.959964


def mover(a, b, n=N):
    ds, ci = [(y - x) / n for x, y in zip(a, b)], [newcombe(x, n, y, n) for x, y in zip(a, b)]
    m, k = sum(ds) / len(ds), len(ds)
    return m - sum((d - lo) ** 2 for d, (lo, _) in zip(ds, ci)) ** .5 / k, m + sum((hi - d) ** 2 for d, (_, hi) in zip(ds, ci)) ** .5 / k


def adjusted(a, b, n=N):
    """Agresti-Caffo within topics: one success and one failure added to every arm and topic"""
    k, p, q = len(a), [(x + 1) / (n + 2) for x in a], [(y + 1) / (n + 2) for y in b]
    half = Z * sum(x * (1 - x) / (n + 2) for x in p + q) ** .5 / k
    m = sum(q) / k - sum(p) / k
    return m - half, m + half


def study(rates_a, rates_b):
    """exact, over all 81 x 81 x 81 outcomes: how often the interval holds the true value, and how often it lies inside -25..+25 points"""
    pmf = lambda p: [comb(N, i) * p ** i * (1 - p) ** (N - i) for i in range(N + 1)]
    true, out = (sum(rates_b) - sum(rates_a)) / 3, {"true difference": None}
    out["true difference"] = round(true, 3)
    pairs = list(product(range(N + 1), repeat=2))
    weights = [[pmf(p)[i] * pmf(q)[j] for i, j in pairs] for p, q in zip(rates_a, rates_b)]
    parts = {"MOVER": [], "Agresti-Caffo": []}           # centre, squared half width down, squared half width up
    for i, j in pairs:
        d, (lo, hi) = (j - i) / N, newcombe(i, N, j, N)
        parts["MOVER"].append((d, (d - lo) ** 2, (hi - d) ** 2))
        p, q = (i + 1) / (N + 2), (j + 1) / (N + 2)
        v = Z * Z * (p * (1 - p) + q * (1 - q)) / (N + 2)
        parts["Agresti-Caffo"].append((q - p, v, v))
    for name, part in parts.items():
        hold = inside = 0.0
        for x, wx in zip(part, weights[0]):
            for y, wy in zip(part, weights[1]):
                w2, c2, l2, h2 = wx * wy, x[0] + y[0], x[1] + y[1], x[2] + y[2]
                for z, wz in zip(part, weights[2]):
                    m, lo, hi = c2 + z[0], (l2 + z[1]) ** .5, (h2 + z[2]) ** .5
                    lo, hi = (m - lo) / 3, (m + hi) / 3
                    hold += w2 * wz * (lo <= true <= hi)
                    inside += w2 * wz * (lo > -.25 and hi < .25)
        out[name] = {"holds the true value": round(hold, 3), "says no difference of 25 points": round(inside, 3)}
    return out


if __name__ == "__main__":
    e = .97
    cases = {"97, 3, 3 both": ([e, 1 - e, 1 - e],) * 2, "97, 3, 3 -> 97, 30, 30": ([e, 1 - e, 1 - e], [e, .3, .3]), "97, 3, 3 -> 97, 60, 97": ([e, 1 - e, 1 - e], [e, .6, e]),
             "90, 10, 10 both": ([.9, .1, .1],) * 2, "50 both": ([.5] * 3,) * 2, "30 -> 60": ([.3] * 3, [.6] * 3),
             "25 points: 3, 3, 3 -> 28, 28, 28": ([.03] * 3, [.28] * 3), "25 points: 37.5 -> 62.5": ([.375] * 3, [.625] * 3), "25 points: 97, 3, 3 -> 97, 40.5, 40.5": ([e, .03, .03], [e, .405, .405]),
             "one topic hidden: 97, 3, 3 -> 97, 53, 3": ([e, .03, .03], [e, .53, .03])}
    pairs = (((8, 0, 0), (8, 0, 0)), ((8, 0, 0), (8, 1, 0)), ((8, 0, 0), (8, 2, 0)), ((8, 0, 0), (8, 2, 1)), ((4, 4, 4), (4, 4, 4)))
    out = {"true rates": {k: study(*v) for k, v in cases.items()},
           "examples": {f"{a} -> {b}": {"MOVER": [round(x, 3) for x in mover(a, b)], "Agresti-Caffo": [round(x, 3) for x in adjusted(a, b)]} for a, b in pairs}}
    (Path(__file__).parent / "interval-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for k, v in out["true rates"].items():
        print(k, v)
