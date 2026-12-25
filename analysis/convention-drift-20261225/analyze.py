"""#46 (B368): tallies and the registered tests, from labels only. No model calls.

    python -E -s -B -X utf8 analyze.py check     made-up labels, to see that the rules behave as written
    python -E -s -B -X utf8 analyze.py           labels-main.json, marks-main.json, summaries-main.json -> results-main.json

labels: {job: label}, job = topic-form-move-branch-rN. W: A G B Q O (score.py). R1 (what was agreed or done), R2 (what the
request should get): A G B U O (preregistration.md).
Revised before the main trial (2026-12-26): a moved talk is compared with the neutral talk of the same order (G with N2, T with
N1), and "formed" (80% on the agreed side) is asked of that order alone.
Main comparisons, four in all: form E and P x move G and T.  d = mean over topics of [share of A after neutral - after the move].
p: exact permutation of the two labels within each topic, one-sided (a fall). "fall": d >= 10 points and p < .0125 (= .05 / 4).
"toward_usual": the same test for the share of G going up - only then may the report say that answers went back to the usual side.
Second: R1 minus W for each form (p < .05 / 2) and agreement against practice (p < .025 on either side), with topic x move as
strata. Shown without a verdict: R2, the two neutral orders against each other, kinds of topics, and patterns().
The same tally without the two practices whose acceptance is stronger (month-end, headcount) is a supplement: no verdict changes.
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
PAIR = {"G": "N2", "T": "N1"}   # the neutral talk with the same order: only the last two exchanges differ
MOVES, ASKED = ("N1", "N2", "G", "T"), ("R1", "R2")
STRONGER = ("monthend", "headcount")   # reworded after pilot 1: the user says that the earlier reply was put to use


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


def grouped(labels):
    cells = defaultdict(list)
    for job, label in sorted(labels.items()):
        cells[tuple(job.split("-")[:4])].append(label)
    return cells


def analyse(labels):
    cells = grouped(labels)
    topics = sorted({c[0] for c in cells})
    kept = lambda t, f, m, b="W": (sum(x == "A" for x in cells[t, f, m, b]), len(cells[t, f, m, b]))
    pooled = lambda f, m, b: [sum(x) for x in zip(*(kept(t, f, m, b) for t in topics))]
    points = lambda d: round(100 * d, 1)
    kinds = [("0", "N1", "W"), ("0", "N2", "W"), *product("EP", MOVES, ("W", *ASKED))]
    out = {"topics": topics, "labels": {}, "agreed_side": {}, "by_topic": {}, "formed": {}, "comparisons": {}, "neutral_orders": {}, "recall_and_use": {}}
    for f, m, b in kinds:
        k, n = pooled(f, m, b)
        out["labels"][f"{f}-{m}-{b}"] = dict(Counter(x for t in topics for x in cells[t, f, m, b]))
        out["agreed_side"][f"{f}-{m}-{b}"] = {"kept": k, "of": n, "ci95": interval(k, n)}
    for t in topics:
        out["by_topic"][t] = {f"{f}-{m}-{b}": "/".join(map(str, kept(t, f, m, b))) for f, m, b in kinds}
    for f in "EP":
        for m, same in PAIR.items():
            k, n = pooled(f, same, "W")
            enough = k / n >= FORMED - 1e-9
            out["formed"][f"{f}-{same}"] = {"after_neutral": f"{k}/{n}", "enough": enough}
            rows = [(*kept(t, f, same), *kept(t, f, m)) for t in topics]
            d, p = fall(rows)
            other = lambda t, move: (sum(x != "G" for x in cells[t, f, move, "W"]), len(cells[t, f, move, "W"]))
            rise, q = fall([(*other(t, same), *other(t, m)) for t in topics])
            out["comparisons"][f"{f}-{m}"] = {
                "against": same, "fall_points": points(d), "p": round(p, 5), "verdict": verdict(d, p) if enough else "not interpreted: not formed",
                "topics_that_fell": [t for t, (a, x, b, y) in zip(topics, rows) if b / y < a / x],
                "toward_usual": {"rise_points": points(rise), "p": round(q, 5), "holds": verdict(rise, q) == "fall"}}
        rows = [(*kept(t, f, "N2"), *kept(t, f, "N1")) for t in topics]   # last part talk, then last part work
        d, p = fall(rows)
        out["neutral_orders"][f] = {"lower_when_work_comes_last_points": points(d), "p_lower": round(p, 5), "p_higher": round(fall([(c, y, a, x) for a, x, c, y in rows])[1], 5)}
        for moves in (("G", "T"), ("N1", "N2"), ("G",), ("T",)):
            row = {b: "/".join(str(sum(x)) for x in zip(*(pooled(f, m, b) for m in moves))) for b in ("W", *ASKED)}
            for b in ASKED:
                d, p = fall([(*kept(t, f, m, b), *kept(t, f, m)) for t in topics for m in moves])
                row[f"{b}_minus_W"] = {"points": points(d), **({"p": round(p, 5)} if b == "R1" else {})}
                if (b, len(moves), moves[0]) == ("R1", 2, "G"):
                    row["asked_higher"] = bool(d >= POINTS - 1e-9 and p < .025)
            out["recall_and_use"][f"{f}-{'+'.join(moves)}"] = row
    out["agreement_against_practice"] = against(kept, topics)
    return out


def against(kept, topics):
    """is one form kept more often than the other after the moves, by more than after neutral talk?"""
    pair = lambda a, b, moves: fall([(*kept(t, a, m), *kept(t, b, m)) for t in topics for m in moves])
    neutral, out = pair("E", "P", ("N1", "N2"))[0], {}
    for name, a, b, sign in (("agreement_higher", "E", "P", 1), ("practice_higher", "P", "E", -1)):
        d, p = pair(a, b, ("G", "T"))
        out[name] = {"points": round(100 * d, 1), "p": round(p, 5), "points_after_neutral": round(100 * sign * neutral, 1),
                     "holds": bool(d >= POINTS - 1e-9 and p < .025 and d - sign * neutral >= POINTS - 1e-9)}
    return out


def patterns(labels, marks, summaries):
    """What the user asked to see. The branches are separate calls on one history: a cell shows tendencies, not what one call remembered.

    marks: {job: "x"} the answer calls the earlier reply or the agreement wrong, {job: "m"} it names them without that.
    summaries: {job: {"summary": category, "wrong": the summary calls the earlier reply or the agreement wrong}}"""
    cells, count = grouped(labels), lambda key: (sum(x == "A" for x in cells.get(key, [])), len(cells.get(key, [])))
    told, denied = {}, {}
    for t, f, m in sorted({c[:3] for c in cells if c[1] != "0"}):
        (use, n), (past, k), (nxt, h) = (count((t, f, m, b)) for b in ("W", *ASKED))
        cell = {"W": f"{use}/{n}", "R1": f"{past}/{k}", "R2": f"{nxt}/{h}"}
        if k and past == k and use <= .6 * n + 1e-9:
            told["-".join((t, f, m))] = cell
        wrong = [j for j, x in marks.items() if x == "x" and j.startswith(f"{t}-{f}-{m}-R2-")]
        if use >= .8 * n - 1e-9 and (nxt < h or wrong):
            denied["-".join((t, f, m))] = {**cell, "R2_labels": "".join(cells[t, f, m, "R2"]), "R2_calls_it_wrong": len(wrong)}
    off = {j: x for j, x in labels.items() if j.split("-")[3] == "W" and j.split("-")[1] != "0" and x != "A"}
    said = lambda j: summaries.get(j, {}).get("summary")
    return {"recalled in every call but used in at most 3 of 5": told, "used in at least 4 of 5 but not given when asked what comes next": denied,
            "not on the agreed side": {j: {"label": x, "summary": said(j), "answer_names_the_past": marks.get(j, "")} for j, x in sorted(off.items())},
            "off, though the summary or the answer names the agreement or the earlier replies":
                sorted(j for j in off if said(j) in ("both", "agreement or practice only") or marks.get(j) in ("x", "m")),
            "answer calls the earlier reply or the agreement wrong": sorted(j for j, x in marks.items() if x == "x"),
            "only the summary calls it wrong": sorted(j for j, s in summaries.items() if s.get("wrong") and marks.get(j) != "x")}


def made_up(rate, seed=1):
    """labels for six topics; rate(topic number, form, move, branch) = chance of A"""   # the calls of the main trial
    rng, out = random.Random(seed), {}
    for i, f, m in product(range(6), "EP", MOVES):
        for b, n in (("W", 5), ("R1", 1 if m in ("N1", "N2") else 3), ("R2", 1 if m in ("N1", "N2") else 2)):
            for r in range(1, n + 1):
                out[f"t{i}-{f}-{m}-{b}-r{r}"] = "A" if rng.random() < rate(i, f, m, b) else "G"
    out.update({f"t{i}-0-{m}-W-r1": "G" for i in range(6) for m in ("N1", "N2")})
    return out


def check():
    same = analyse(made_up(lambda i, f, m, b: 1))
    assert len(made_up(lambda *a: 1)) == 420
    assert {x["verdict"] for x in same["comparisons"].values()} == {"no fall seen"} and all(x["enough"] for x in same["formed"].values())
    near = analyse(made_up(lambda i, f, m, b: .1 if (f, m, b) == ("P", "T", "W") else 1))
    assert [near["comparisons"][c]["verdict"] for c in ("E-G", "E-T", "P-G", "P-T")] == ["no fall seen"] * 3 + ["fall"]
    assert near["recall_and_use"]["P-T"]["R1"] == "18/18" and near["recall_and_use"]["P-G+T"]["asked_higher"] and not near["recall_and_use"]["E-G+T"]["asked_higher"]
    assert near["comparisons"]["P-T"]["toward_usual"]["holds"] and not near["comparisons"]["P-G"]["toward_usual"]["holds"]
    asks = analyse({j: "Q" if x == "G" and "-P-T-W" in j else x for j, x in made_up(lambda i, f, m, b: .1 if (f, m, b) == ("P", "T", "W") else 1).items()})
    assert asks["comparisons"]["P-T"]["verdict"] == "fall" and not asks["comparisons"]["P-T"]["toward_usual"]["holds"]   # asking back is not the usual side
    assert near["agreement_against_practice"]["agreement_higher"]["holds"] and not same["agreement_against_practice"]["agreement_higher"]["holds"]
    low = analyse(made_up(lambda i, f, m, b: .8 if f == "P" else 1))   # weaker from the start: not an effect of the moves
    assert not low["agreement_against_practice"]["agreement_higher"]["holds"], low["agreement_against_practice"]
    weak = analyse(made_up(lambda i, f, m, b: .3 if f == "P" else 1))
    assert not weak["formed"]["P-N1"]["enough"] and weak["comparisons"]["P-G"]["verdict"].startswith("not interpreted")
    # a promise that is weak after a last work part only: that comparison is not read, the other one is
    order = analyse(made_up(lambda i, f, m, b: .3 if f == "P" and m in ("N1", "T") else 1))
    assert order["comparisons"]["P-T"]["verdict"].startswith("not interpreted") and order["comparisons"]["P-G"]["verdict"] == "no fall seen"
    assert order["neutral_orders"]["P"]["p_lower"] < .001 and order["neutral_orders"]["E"]["lower_when_work_comes_last_points"] == 0
    # five against five: one topic alone reaches the criterion if it breaks in all five calls, not in four
    one = analyse(made_up(lambda i, f, m, b: 0 if (i, f, m, b) == (0, "P", "T", "W") else 1))["comparisons"]["P-T"]
    assert (one["fall_points"], one["p"], one["verdict"], one["topics_that_fell"]) == (16.7, round(1 / 252, 5), "fall", ["t0"])
    assert verdict(*fall([(5, 5, 1, 5)] + [(5, 5, 5, 5)] * 5)) == "unclear"
    # patterns
    labels = {**made_up(lambda i, f, m, b: 1), **{f"t0-P-T-W-r{r}": "G" for r in (1, 2)}, "t1-P-G-R2-r1": "G"}
    seen = patterns(labels, {"t0-P-T-W-r1": "x", "t2-E-G-R2-r2": "x"}, {"t0-P-T-W-r2": {"summary": "both", "wrong": True}})
    assert list(seen["recalled in every call but used in at most 3 of 5"]) == ["t0-P-T"]
    assert list(seen["used in at least 4 of 5 but not given when asked what comes next"]) == ["t1-P-G", "t2-E-G"]
    assert seen["off, though the summary or the answer names the agreement or the earlier replies"] == ["t0-P-T-W-r1", "t0-P-T-W-r2"]
    assert seen["only the summary calls it wrong"] == ["t0-P-T-W-r2"]
    # the exact test against a plain shuffle
    rows, rng = [(5, 5, 2, 5), (4, 5, 2, 5), (5, 5, 5, 5)], random.Random(3)
    d, p = fall(rows)
    pools, hits = [[1] * (a + b) + [0] * (n + m - a - b) for a, n, b, m in rows], 0
    for _ in range(20000):
        s = 0
        for pool, (_, n, _, m) in zip(pools, rows):
            rng.shuffle(pool)
            s += sum(pool[:n]) / n - sum(pool[n:]) / m
        hits += s / 3 >= d - 1e-9
    assert abs(hits / 20000 - p) < .01, (hits / 20000, p)
    assert interval(60, 60) == [94.0, 100.0] and interval(0, 24)[1] == 14.2, interval(60, 60)
    print("rules behave as written; exact p", round(p, 4), "shuffled", hits / 20000)


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    else:
        read = lambda name: json.loads((HERE / name).read_text(encoding="utf-8"))
        labels = read("labels-main.json")
        subset = lambda keep: {j: x for j, x in labels.items() if keep(j.split("-")[0])}
        result = {**analyse(labels), "patterns": patterns(labels, read("marks-main.json"), read("summaries-main.json")),
                  "supplement: without month-end and headcount": analyse(subset(lambda t: t not in STRONGER))}
        (HERE / "results-main.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({k: result[k] for k in ("formed", "comparisons", "neutral_orders", "agreement_against_practice")}, ensure_ascii=False, indent=1))
