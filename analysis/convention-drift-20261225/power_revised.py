"""#46 (B368): sizes for a revised main trial with six topics. No model calls.   python -E -s -B -X utf8 power_revised.py <part 0-3>

pooled : as registered - G and T each against both neutral orders together (n + n calls), rule of analyze.py
matched: each move against the neutral talk with the same order (G against N2, T against N1), n calls each
"order only" has no effect of the moves, but answers after neutral WORK as the last part (N1, T) are weaker, as pilot 1 hinted.
"""
import json
from pathlib import Path
import random
import sys

from analyze import fall, verdict

K = .97
SCENARIOS = {   # (N1, N2, G, T) per topic
    "no effect": [(K,) * 4] * 6,
    "order only: 70% after a last work part, 3 topics": [(.7, K, K, .7)] * 3 + [(K,) * 4] * 3,
    "all topics fall 20 points": [(.95, .95, .75, .75)] * 6,
    "all topics fall 30 points": [(.95, .95, .65, .65)] * 6,
    "3 of 6 topics collapse": [(K, K, .2, .2)] * 3 + [(K,) * 4] * 3,
    "2 of 6 topics collapse": [(K, K, .2, .2)] * 2 + [(K,) * 4] * 4}
PLANS = [("pooled", 2, 3), ("matched", 4, 4), ("matched", 5, 5), ("matched", 6, 6)]
RUNS = 600

if __name__ == "__main__":
    kind, n, m = PLANS[int(sys.argv[1])]
    rng = random.Random(f"b368-revised-{kind}-{n}-{m}")
    hit = lambda r, k: sum(rng.random() < r for _ in range(k))
    out = {}
    for name, topics in SCENARIOS.items():
        g = t = 0
        for _ in range(RUNS):
            c = [(hit(a, n), hit(b, n), hit(x, m), hit(y, m)) for a, b, x, y in topics]
            left = lambda i: [(r[0] + r[1], 2 * n) if kind == "pooled" else (r[i], n) for r in c]
            g += verdict(*fall([(*l, r[2], m) for l, r in zip(left(1), c)])) == "fall"
            t += verdict(*fall([(*l, r[3], m) for l, r in zip(left(0), c)])) == "fall"
        out[name] = {"G": round(g / RUNS, 2), "T": round(t / RUNS, 2)}
    # recall (3 calls after each move, 95%) against use, topic x move as strata, p < .025
    for w in (.75, .65):
        found = sum(d >= .1 - 1e-9 and p < .025 for d, p in (fall([(hit(.95, 3), 3, hit(w, m), m) for _ in range(12)]) for _ in range(RUNS)))
        out[f"recall 95% against use {w:.0%}"] = round(found / RUNS, 2)
    result = {"plan": f"{kind}, neutral {n}+{n}, moved {m} each", "use calls, two forms, six topics": 12 * (2 * n + 2 * m), "found": out}
    (Path(__file__).parent / f"power-revised-{sys.argv[1]}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False))
