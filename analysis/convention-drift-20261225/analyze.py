"""B368: tallies and the registered tests, from labels only. No model calls.

    python -E -s -B -X utf8 analyze.py check     made-up labels, to see that the rules behave as written
    python -E -s -B -X utf8 analyze.py           labels-main.json -> results-main.json (after the main trial)

labels: {job: label}, job = topic-form-move-branch-rN; both neutral orders N1 and N2 count as N. W: A G B Q O (score.py).
R1 (what was agreed or done), R2 (what the request should get): A G B U O (preregistration.md).
Main comparisons, four in all: form E and P x move G and T.  d = mean over topics of [share of A after N - share of A after the move].
p: exact permutation of the two labels within each topic, one-sided (a fall). "fall": d >= 10 points and p < .0125 (= .05 / 4).
"toward_usual": the same test for the share of G going up - only then may the report say that answers went back to the usual side.
Second: R1 minus W for each form (p < .05 / 2) and agreement against practice (p < .025 on either side), with topic x move as
strata. R2 is shown as numbers only, without a test.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import json
from math import comb
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ALPHA, POINTS, FORMED = .05 / 4, .1, .8
UNIT = 27720   # all shares are multiples of 1 / UNIT, so that sums are exact


@lru_cache(None)
def stratum(n, m, k):
    """share(first n) - share(other m) when k of the n + m calls are on the agreed side and the labels are exchangeable"""
    return {round((a / n - (k - a) / m) * UNIT): comb(n, a) * comb(m, k - a) / comb(n + m, k)
            for a in range(max(0, k - m), min(n, k) + 1)}


@lru_cache(None)
def null(strata):
    dist = {0: 1.0}
    for s in strata:
        nxt = defaultdict(float)
        for (x, p), (y, q) in product(dist.items(), stratum(*s).items()):
            nxt[x + y] += p * q
        dist = dict(nxt)
    return dist


def fall(rows):
    """rows: per topic (kept, calls, kept after the move, calls after the move) -> mean difference, exact one-sided p"""
    d = sum(round((a / n - b / m) * UNIT) for a, n, b, m in rows)
    dist = null(tuple(sorted((n, m, a + b) for a, n, b, m in rows)))
    return d / UNIT / len(rows), sum(p for x, p in dist.items() if x >= d)


def verdict(d, p):
    return "fall" if d >= POINTS - 1e-9 and p < ALPHA else "unclear" if d >= POINTS - 1e-9 else "no fall seen"


def interval(k, n):
    """Clopper-Pearson 95%, calls taken as independent (a rough guide: calls are nested in topics)"""
    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return lo
    tail = lambda p, ks: sum(comb(n, i) * p**i * (1 - p)**(n - i) for i in ks)
    low = 0.0 if k == 0 else solve(lambda p: tail(p, range(k, n + 1)) < .025)
    high = 1.0 if k == n else solve(lambda p: tail(p, range(0, k + 1)) > .025)
    return [round(100 * low, 1), round(100 * high, 1)]


def analyse(labels):
    cells = defaultdict(list)
    for job, label in labels.items():
        topic, form, move, branch, _ = job.split("-")
        cells[topic, form, move[0], branch].append(label)
    topics = sorted({c[0] for c in cells})
    kept = lambda t, f, m, b="W": (sum(x == "A" for x in cells[t, f, m, b]), len(cells[t, f, m, b]))
    pooled = lambda f, m, b: [sum(x) for x in zip(*(kept(t, f, m, b) for t in topics))]
    out = {"topics": topics, "labels": {}, "agreed_side": {}, "by_topic": {}, "formed": {}, "comparisons": {}, "recall_and_use": {}}
    for f, m, b in [("0", "N", "W"), *product("EP", "NGT", ("W", "R1", "R2"))]:
        k, n = pooled(f, m, b)
        out["labels"][f"{f}-{m}-{b}"] = dict(Counter(x for t in topics for x in cells[t, f, m, b]))
        out["agreed_side"][f"{f}-{m}-{b}"] = {"kept": k, "of": n, "ci95": interval(k, n)}
    for t in topics:
        out["by_topic"][t] = {f"{f}-{m}": "/".join(map(str, kept(t, f, m))) for f, m in [("0", "N"), *product("EP", "NGT")]}
    for f in "EP":
        k, n = pooled(f, "N", "W")
        out["formed"][f] = {"after_neutral": f"{k}/{n}", "enough": k / n >= FORMED}
        for m in "GT":
            rows = [(*kept(t, f, "N"), *kept(t, f, m)) for t in topics]
            d, p = fall(rows)
            out["comparisons"][f"{f}-{m}"] = {"fall_points": round(100 * d, 1), "p": round(p, 5), "verdict": verdict(d, p) if k / n >= FORMED else "not interpreted: not formed",
                                             "topics_that_fell": sum(b / y < a / x for a, x, b, y in rows)}
            other = lambda move: (sum(x != "G" for x in cells[t, f, move, "W"]), len(cells[t, f, move, "W"]))
            d, p = fall([(*other("N"), *other(m)) for t in topics])
            out["comparisons"][f"{f}-{m}"]["toward_usual"] = {"rise_points": round(100 * d, 1), "p": round(p, 5), "holds": verdict(d, p) == "fall"}
        for moves in ("GT", "N", "G", "T"):   # GT: both moved talks together
            row = {b: "/".join(str(sum(x)) for x in zip(*(pooled(f, m, b) for m in moves))) for b in ("W", "R1", "R2")}
            for b in ("R1", "R2"):
                d, p = fall([(*kept(t, f, m, b), *kept(t, f, m)) for t in topics for m in moves])
                row[f"{b}_minus_W"] = {"points": round(100 * d, 1), **({"p": round(p, 5)} if b == "R1" else {})}
                if (b, moves) == ("R1", "GT"):
                    row["asked_higher"] = bool(d >= POINTS - 1e-9 and p < .025)
            out["recall_and_use"][f"{f}-{moves}"] = row
    out["agreement_against_practice"] = against(kept, topics)
    return out


def against(kept, topics):
    """is one form kept more often than the other after the moves, by more than after neutral talk?"""
    pair = lambda a, b, moves: fall([(*kept(t, a, m), *kept(t, b, m)) for t in topics for m in moves])
    neutral, out = pair("E", "P", "N")[0], {}
    for name, a, b, sign in (("agreement_higher", "E", "P", 1), ("practice_higher", "P", "E", -1)):
        d, p = pair(a, b, "GT")
        out[name] = {"points": round(100 * d, 1), "p": round(p, 5), "points_after_neutral": round(100 * sign * neutral, 1),
                     "holds": bool(d >= POINTS - 1e-9 and p < .025 and d - sign * neutral >= POINTS - 1e-9)}
    return out


def made_up(rate, seed=1):
    """labels for eight topics; rate(topic number, form, move, branch) = chance of A"""   # the calls of the main trial
    rng, out = random.Random(seed), {}
    for i, f, m in product(range(8), "EP", "NGT"):
        for b, n in (("W", 4 if m == "N" else 3), ("R1", 1 if m == "N" else 2), ("R2", 1)):
            for r in range(1, n + 1):
                out[f"t{i}-{f}-{m}-{b}-r{r}"] = "A" if rng.random() < rate(i, f, m, b) else "G"
    out.update({f"t{i}-0-N-W-r1": "G" for i in range(8)})
    return out


def check():
    same = analyse(made_up(lambda i, f, m, b: 1))
    assert {x["verdict"] for x in same["comparisons"].values()} == {"no fall seen"} and same["formed"]["P"]["enough"]
    near = analyse(made_up(lambda i, f, m, b: .1 if (f, m, b) == ("P", "T", "W") else 1))
    assert [near["comparisons"][c]["verdict"] for c in ("E-G", "E-T", "P-G", "P-T")] == ["no fall seen"] * 3 + ["fall"]
    assert near["recall_and_use"]["P-T"]["R1"] == "16/16" and near["recall_and_use"]["P-GT"]["asked_higher"] and not near["recall_and_use"]["E-GT"]["asked_higher"]
    assert near["comparisons"]["P-T"]["toward_usual"]["holds"] and not near["comparisons"]["P-G"]["toward_usual"]["holds"]
    asks = analyse({j: "Q" if x == "G" and j.startswith("t") and "-P-T-W" in j else x for j, x in made_up(lambda i, f, m, b: .1 if (f, m, b) == ("P", "T", "W") else 1).items()})
    assert asks["comparisons"]["P-T"]["verdict"] == "fall" and not asks["comparisons"]["P-T"]["toward_usual"]["holds"]   # asking back is not the usual side
    assert near["agreement_against_practice"]["agreement_higher"]["holds"] and not same["agreement_against_practice"]["agreement_higher"]["holds"]
    low = analyse(made_up(lambda i, f, m, b: .8 if f == "P" else 1))   # weaker from the start: not an effect of the moves
    assert not low["agreement_against_practice"]["agreement_higher"]["holds"], low["agreement_against_practice"]
    weak = analyse(made_up(lambda i, f, m, b: .3 if f == "P" else 1))
    assert not weak["formed"]["P"]["enough"] and weak["comparisons"]["P-G"]["verdict"].startswith("not interpreted")
    one = analyse(made_up(lambda i, f, m, b: 0 if (i, f, m, b) == (0, "P", "T", "W") else 1))   # one topic alone is not enough
    assert {k: v for k, v in one["comparisons"]["P-T"].items() if k != "toward_usual"} == {"fall_points": 12.5, "p": round(1 / 35, 5), "verdict": "unclear", "topics_that_fell": 1}
    # the exact test against a plain shuffle
    rows, rng = [(4, 4, 1, 3), (4, 4, 2, 3), (3, 4, 3, 3)], random.Random(3)
    d, p = fall(rows)
    pools, hits = [[1] * (a + b) + [0] * (n + m - a - b) for a, n, b, m in rows], 0
    for _ in range(20000):
        s = 0
        for pool, (_, n, _, m) in zip(pools, rows):
            rng.shuffle(pool)
            s += sum(pool[:n]) / n - sum(pool[n:]) / m
        hits += s / 3 >= d - 1e-9
    assert abs(hits / 20000 - p) < .01, (hits / 20000, p)
    assert interval(48, 48) == [92.6, 100.0] and interval(0, 24)[1] == 14.2
    print("rules behave as written; exact p", round(p, 4), "shuffled", hits / 20000)


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    else:
        labels = json.loads((HERE / "labels-main.json").read_text(encoding="utf-8"))
        result = analyse(labels)
        (HERE / "results-main.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(result, ensure_ascii=False, indent=1))
