"""#46 (B368): the condition "formed" (80% on the agreed side after neutral talk) in the revised main trial. No model calls.

    python -E -s -B -X utf8 power_formed.py      -> power-formed.json

Revised plan: six topics, five calls per topic after each neutral order. The neighbouring work is compared with the neutral order
that ends with work (N1), the general talk with the one that ends with talk (N2). "together": 48 of 60 over both orders.
"by order": 24 of 30 in the order that the comparison uses. Exact, calls taken as independent.
Also: how often "agreement kept better than practice" is found at this size (simulated, rule of analyze.py).
"""
import json
from math import comb
from pathlib import Path
import random

from analyze import fall

K, RUNS = .97, 600
SCENARIOS = {   # chance of the agreed side per topic: (N1, N2)
    "95% after both orders": ([.95] * 6, [.95] * 6),
    "90% after both orders": ([.9] * 6, [.9] * 6),
    "50% after a last work part, all topics": ([.5] * 6, [K] * 6),
    "20% after a last work part, 2 topics": ([.2] * 2 + [K] * 4, [K] * 6)}


def total(rates, calls=5):
    """distribution of the number kept over all topics"""
    out = [1.0]
    for r in rates:
        one = [comb(calls, i) * r**i * (1 - r)**(calls - i) for i in range(calls + 1)]
        out = [sum(out[j] * one[i - j] for j in range(max(0, i - calls), min(i, len(out) - 1) + 1)) for i in range(len(out) + calls)]
    return out


if __name__ == "__main__":
    formed = {}
    for name, (n1, n2) in SCENARIOS.items():
        formed[name] = {"together, 48 of 60": round(sum(total(n1 + n2)[48:]), 3), "by order, for the neighbouring work": round(sum(total(n1)[24:]), 3),
                        "by order, for the general talk": round(sum(total(n2)[24:]), 3)}
    rng = random.Random("b368-agreement-practice")
    hit = lambda r: sum(rng.random() < r for _ in range(5))
    found = {}
    for w in (.75, .65):   # six topics x two moves as strata, p < .025
        found[f"agreement 95%, practice {w:.0%}"] = round(sum(d >= .1 - 1e-9 and p < .025 for d, p in (
            fall([(hit(.95), 5, hit(w), 5) for _ in range(12)]) for _ in range(RUNS))) / RUNS, 2)
    out = {"chance that the condition holds": formed, "agreement kept better than practice, found": found}
    (Path(__file__).parent / "power-formed.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
