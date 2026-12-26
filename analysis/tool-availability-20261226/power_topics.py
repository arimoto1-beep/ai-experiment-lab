"""B200, after the pilot: how large a drop would be found inside a single topic?   python -E -s -B -X utf8 power_topics.py   -> power-topics.json
Exact, no simulation. One-sided exact test, relevant tool against no tool. threshold: 0.05/6 (three topics x two promises, the strictest Holm step)."""
import json
from math import comb
from pathlib import Path

binom = lambda n, k, p: comb(n, k) * p**k * (1 - p)**(n - k)


def p_value(a, b, n):      # a of n without the tool, b of n with it
    return sum(comb(n, k) * comb(n, a + b - k) for k in range(max(0, a + b - n), b + 1)) / comb(2 * n, a + b)


def power(p, q, n, alpha):
    return round(sum(binom(n, a, p) * binom(n, b, q) for a in range(n + 1) for b in range(n + 1) if p_value(a, b, n) <= alpha), 2)


if __name__ == "__main__":
    out = {f"{n} calls per cell": {**{f"98% -> {int(q * 100)}%": power(.98, q, n, .05 / 6) for q in (.7, .5, .4, .3, .1)},
                                   "10/10-type start: largest count with the tool that still counts": max(b for b in range(n + 1) if p_value(n, b, n) <= .05 / 6)} for n in (8, 10, 12, 14)}
    Path(__file__).with_name("power-topics.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))
