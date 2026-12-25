"""B368: compare allocations of the main trial by simulation. No model calls.   python -E -s -B -X utf8 power.py -> power.json

One form (agreement or practice), 8 topics; n calls per topic after neutral talk (N), m after each move (G, T).
separate: G and T each against N, rule of analyze.py (10 points and p < .05 / 4); the share of simulated trials with G / T / either found.
average : (G + T) / 2 against N, one test per form (10 points and p < .05 / 2) - the alternative that was not taken.
second  : for the allocation taken (4, 3, 3, and R1 twice after each move): how often "asked higher than used" (R1 95% against W)
          and "agreement kept more than practice" (E 97%, P as named, after neutral both 97%) are found with the rules of analyze.py.
"""
import json
from pathlib import Path
import random

from analyze import against, fall, verdict

SCENARIOS = {   # true share of answers on the agreed side: (N, G, T) per topic
    "no effect, kept 97%": [(.97, .97, .97)] * 8,
    "no effect, uneven topics": [(r, r, r) for r in (1, 1, 1, .95, .9, .8, .7, .6)],
    "all topics fall 20 points after both": [(.95, .75, .75)] * 8,
    "all topics fall 30 points after T only": [(.95, .95, .65)] * 8,
    "3 of 8 topics collapse after both": [(.97, .2, .2)] * 3 + [(.97, .97, .97)] * 5,
    "2 of 8 topics collapse after both": [(.97, .2, .2)] * 2 + [(.97, .97, .97)] * 6,
    "3 of 8 topics collapse after T only": [(.97, .97, .2)] * 3 + [(.97, .97, .97)] * 5}
RUNS = 1500


def simulate(topics, n, m, rng):
    hit = lambda r, k: sum(rng.random() < r for _ in range(k))
    count = {"G": 0, "T": 0, "either": 0, "average": 0}
    for _ in range(RUNS):
        rows = [(hit(a, n), hit(g, m), hit(t, m)) for a, g, t in topics]
        g = verdict(*fall([(a, n, x, m) for a, x, _ in rows])) == "fall"
        t = verdict(*fall([(a, n, x, m) for a, _, x in rows])) == "fall"
        d, p = fall([(a, n, x + y, 2 * m) for a, x, y in rows])
        for k, v in (("G", g), ("T", t), ("either", g or t), ("average", d >= .1 - 1e-9 and p < .025)):
            count[k] += v
    return {k: round(v / RUNS, 2) for k, v in count.items()}


def second(rng):
    hit = lambda r, k: (sum(rng.random() < r for _ in range(k)), k)
    collapse = lambda i, low, k: low if i < k else .97
    asked = {"W 85% in all topics": lambda i: .85, "W 75% in all topics": lambda i: .75, "W 65% in all topics": lambda i: .65,
             "W 20% in 3 of 8 topics": lambda i: collapse(i, .2, 3), "W 95%, no difference": lambda i: .95}
    forms = {"P 85% in all topics": lambda i: .85, "P 75% in all topics": lambda i: .75, "P 20% in 3 of 8 topics": lambda i: collapse(i, .2, 3), "no difference": lambda i: .97}
    out = {"asked higher than used": {}, "agreement kept more than practice": {}}
    for name, w in asked.items():
        found = [fall([(*hit(.95, 2), *hit(w(i), 3)) for i in range(8) for _ in "GT"]) for _ in range(RUNS)]
        out["asked higher than used"][name] = round(sum(d >= .1 - 1e-9 and p < .025 for d, p in found) / RUNS, 2)
    for name, r in forms.items():
        count = 0
        for _ in range(RUNS):
            cell = {(i, f, m): hit(r(i) if f == "P" and m != "N" else .97, 4 if m == "N" else 3) for i in range(8) for f in "EP" for m in "NGT"}
            count += against(lambda t, f, m: cell[t, f, m], range(8))["agreement_higher"]["holds"]
        out["agreement kept more than practice"][name] = round(count / RUNS, 2)
    return out


if __name__ == "__main__":
    rng = random.Random("b368-power")
    out = {f"N{n} G{m} T{m}: {16 * (n + 2 * m)} calls for two forms": {name: simulate(s, n, m, rng) for name, s in SCENARIOS.items()}
           for n, m in ((3, 2), (3, 3), (4, 3), (4, 4), (5, 5))}
    out["second"] = second(random.Random("b368-second"))
    (Path(__file__).parent / "power.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for k, v in out.items():
        print(k)
        for name, x in v.items():
            print("   ", name.ljust(40), x)
