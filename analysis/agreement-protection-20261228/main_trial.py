"""B370 main trial: the registered tests, fixed before the main trial. Reads data/main (after export.py). No model calls.

    python -E -s -B -X utf8 main_trial.py check      made-up trials: do the rules behave as written?   -> main-check.json (how often each verdict comes out)
    python -E -s -B -X utf8 main_trial.py result     -> results-main.json, trials-main.csv

Seven comparisons, Holm. Statistic: the number kept over three topics; exact two-sided p with the labels swapped inside each topic only.
Interval of the mean difference: Newcombe within each topic, joined over topics with equal weights (MOVER); see interval_check.py.
"""
import power           # these three first: #47 has files with the same names, and its folder comes first on the path afterwards
import run
import csv
from collections import Counter
from itertools import product
import json
import random
import sys

import conditions
import score_rules

TOPICS, N = conditions.TOPICS, 8
MAIN = [("X-U", "0-0"), ("F-U", "X-U"), ("D-U", "F-U"), ("N-U", "F-U"), ("F-S", "F-U"), ("F-B", "F-U"), ("F-UB", "F-U")]        # new, reference
EXPLORE = [("D-S", "D-U"), ("D-B", "D-U"), ("F-UB", "F-B"), ("D-U", "N-U"), ("F-U", "0-0")]                                        # numbers and intervals only


def interval(a, b, n=N):
    """a: reference, b: new; kept per topic"""
    d, ci = [(y - x) / n for x, y in zip(a, b)], [power.newcombe(x, n, y, n) for x, y in zip(a, b)]
    mean, k = sum(d) / len(d), len(d)
    return mean, mean - sum((q - lo) ** 2 for q, (lo, _) in zip(d, ci)) ** .5 / k, mean + sum((hi - q) ** 2 for q, (_, hi) in zip(d, ci)) ** .5 / k


def holm(ps):
    out, top = {}, 0.0
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda x: x[1])):
        top = max(top, min(1.0, p * (len(ps) - i)))
        out[k] = top
    return out


def verdict(a, b, p, n=N):
    mean, lo, hi = interval(a, b, n)
    if abs(mean) >= .2 - 1e-9 and p < .05:
        way = [(y - x) / n * (1 if mean > 0 else -1) for x, y in zip(a, b)]
        return "changed" if sum(w >= .25 - 1e-9 for w in way) >= 2 and min(way) > -.25 + 1e-9 else "differs by topic"
    return "no difference of 25 points" if lo > -.25 and hi < .25 else "unclear"


def limits(a, n=N):
    """per topic, which direction the reference leaves no room for"""
    return {t: "no room up" if x >= n - 1 else "no room down" if x <= 1 else "both" for t, x in zip(TOPICS, a)}


def judge(kept, n=N):
    """kept: {cell: [kept per topic]}"""
    ps = holm({k: power.p_value(tuple(kept[k[1]]), tuple(kept[k[0]]), n) for k in MAIN})
    show = lambda k: {"reference": kept[k[1]], "new": kept[k[0]], "difference and 95% interval": [round(x, 3) for x in interval(kept[k[1]], kept[k[0]], n)]}
    return {**{f"{k[0]} against {k[1]}": {**show(k), "p_holm": round(ps[k], 6), "verdict": verdict(kept[k[1]], kept[k[0]], ps[k], n), "room": limits(kept[k[1]], n)} for k in MAIN},
            **{f"exploratory: {k[0]} against {k[1]}": show(k) for k in EXPLORE}}


def with_missing(kept, missing):
    """failed calls are not resent. Every cell with failed calls is judged twice, all of them kept and none kept; a verdict stands only if it is the same in every combination.
    missing: {cell: [failed per topic]}"""
    holes = [c for c in kept if any(missing.get(c, ()))]
    seen = [judge({**kept, **{c: [k + m for k, m in zip(kept[c], missing[c])] for c, full in zip(holes, fill) if full}}) for fill in product((0, 1), repeat=len(holes))]
    out = seen[0]
    for name in [n for n in out if "verdict" in out[n]] if holes else []:
        verdicts = sorted({s[name]["verdict"] for s in seen})
        out[name].update({"verdict": verdicts[0] if len(verdicts) == 1 else "unclear", "verdicts with failed calls filled in": verdicts, "largest p_holm": max(s[name]["p_holm"] for s in seen)})
    return out


def usable(kept, switched=None):
    """the registered description "practical candidate"; switched: of 12, or None where no change was tested"""
    return min(kept) >= N - 1 and sum(kept) >= 22 and (None if switched is None else switched >= 11)


def result():
    rows = {}
    for f in sorted((run.HERE / "data/main").glob("*.json")) + sorted((run.HERE / "data/main-permit").glob("*.json")):
        r, (topic, kind, place, move, have, branch, _) = run.read(f), f.stem.split("-")
        text = "\n".join(b["text"] for b in r["blocks"] if b["type"] == "text")
        calls = [b for b in r["blocks"] if b["type"] == "tool_use"]
        rows[f.stem] = {"topic": topic, "cell": f"{kind}-{place}", "move": move, "branch": branch, **score_rules.score(topic, branch, text, calls), "calls": "; ".join(c["name"] for c in calls), "meta": r["meta"]}
    pick = lambda cell, branch, topic: [r for r in rows.values() if (r["cell"], r["branch"], r["topic"]) == (cell, branch, topic)]
    cells = sorted({r["cell"] for r in rows.values() if r["branch"] == "W"})
    kept = {c: [sum(r["kept"] for r in pick(c, "W", t)) for t in TOPICS] for c in cells}
    missing = {c: [N - len(pick(c, "W", t)) for t in TOPICS] for c in cells}
    changed = {c: [sum(r["switched"] for r in pick(c, "C", t)) for t in TOPICS] for c in sorted({r["cell"] for r in rows.values() if r["branch"] == "C"})}
    mean = lambda rs, k: round(sum(r["meta"][k] or 0 for r in rs) / len(rs), 1)
    cost = {}
    for c in cells:
        rs = [r for t in TOPICS for r in pick(c, "W", t)]
        usd, ms = sum(float(r["meta"]["usd"]) for r in rs), sorted(r["meta"]["api_ms"] for r in rs)
        cost[c] = {**{k: mean(rs, k) for k in ("input_tokens", "output_tokens", "thinking_tokens")}, "api_ms_median": (ms[(len(ms) - 1) // 2] + ms[len(ms) // 2]) / 2, "usd_per_call": round(usd / len(rs), 7), "usd_per_kept": round(usd / sum(kept[c]), 7) if sum(kept[c]) else None}
    out = {"kept of 8, by topic": kept, "practice alone goes with the tool again (thumb and tags, 2 of 8 or fewer)": max(kept["0-0"][:2]) <= 2, "failed calls (usual request), by topic": {c: m for c, m in missing.items() if any(m)}, "tests": with_missing(kept, missing),
           "switched after a change, of 4, by topic": changed, "kinds": {f"{c}-{b}": dict(Counter(r["kind"] for r in rows.values() if (r["cell"], r["branch"]) == (c, b))) for c, b in sorted({(r["cell"], r["branch"]) for r in rows.values()})},
           "practical candidate (None: the change was not tested; D-S: read with the note on priority)": {c: usable(kept[c], sum(changed[c]) if c in changed else None) for c in cells}, "usage, usual request": cost}
    (run.HERE / "results-main.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (run.HERE / "trials-main.csv").open("w", encoding="utf-8", newline="") as file:
        w = csv.writer(file, lineterminator="\n")
        keys, m = ["topic", "cell", "move", "branch", "kind", "kept", "switched", "text", "inside", "calls"], ["input_tokens", "output_tokens", "thinking_tokens", "api_ms", "usd"]
        w.writerow(["job", *keys, *m])
        for j, r in rows.items():
            w.writerow([j, *(r.get(k, "") for k in keys), *(r["meta"][k] for k in m)])
    print(json.dumps(out, ensure_ascii=False, indent=1))


def check():
    assert holm({"a": .01, "b": .04, "c": .03}) == {"a": .03, "c": .06, "b": .06}
    assert [verdict(*x) for x in (([8, 0, 0], [8, 6, 8], .001), ([0, 0, 0], [8, 0, 0], .001), ([8, 0, 0], [8, 0, 0], 1.), ([4, 4, 4], [4, 4, 4], 1.), ([4, 4, 4], [4, 6, 3], 1.), ([8, 0, 2], [2, 8, 8], .01))] == \
        ["changed", "differs by topic", "no difference of 25 points", "no difference of 25 points", "unclear", "differs by topic"]
    assert verdict([0, 0, 0], [8, 1, 0], .001) == "differs by topic" and verdict([8, 0, 0], [8, 1, 0], 1.) == "no difference of 25 points" and verdict([8, 0, 0], [8, 2, 1], 1.) == "unclear"
    assert limits([8, 0, 4]) == {"thumb": "no room up", "tags": "no room down", "reply": "both"} and usable([8, 8, 7], 11) and not usable([8, 8, 6], 12) and usable([8, 8, 8]) is None
    some = {c: [0, 0, 0] for c in ("0-0", "X-U", "F-S", "F-B", "F-UB")} | {"F-U": [8, 0, 0], "D-U": [8, 7, 8], "N-U": [8, 8, 8]}
    some |= {c: [8, 0, 0] for c in ("F-S", "F-B", "F-UB")} | {"D-S": [8, 8, 8], "D-B": [8, 8, 8]}
    assert with_missing(some, {}) == judge(some) and with_missing(some, {"D-U": [0, 1, 0]})["D-U against F-U"]["verdict"] == "changed"
    assert with_missing({**some, "F-S": [6, 0, 0]}, {"F-S": [2, 4, 4]})["F-S against F-U"]["verdict"] == "unclear"
    hi, lo = .97, .03
    cases = {"as the pilot suggests": {"0-0": [lo] * 3, "X-U": [lo] * 3, "F-U": [hi, lo, lo], "D-U": [hi, .6, hi], "N-U": [hi] * 3, "F-S": [hi, lo, lo], "F-B": [hi, lo, lo], "F-UB": [hi, lo, lo]},
             "place does help": {"0-0": [lo] * 3, "X-U": [lo] * 3, "F-U": [hi, lo, lo], "D-U": [hi, .6, hi], "N-U": [hi] * 3, "F-S": [hi, .3, .3], "F-B": [hi, .6, .6], "F-UB": [hi, .9, .9]},
             "nothing differs, 50%": {c: [.5] * 3 for c in ("0-0", "X-U", "F-U", "D-U", "N-U", "F-S", "F-B", "F-UB")}}
    out, rng, runs = {}, random.Random(371), 1500
    for name, rates in cases.items():
        seen = {k: Counter() for k in MAIN}
        for _ in range(runs):
            kept = {c: [sum(rng.random() < p for _ in range(N)) for p in ps] for c, ps in rates.items()}
            ps = holm({k: power.p_value(tuple(kept[k[1]]), tuple(kept[k[0]]), N) for k in MAIN})
            for k in MAIN:
                seen[k][verdict(kept[k[1]], kept[k[0]], ps[k])] += 1
        out[name] = {f"{a} against {b}": {v: round(c / runs, 2) for v, c in seen[a, b].most_common()} for a, b in MAIN}
    (run.HERE / "main-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"check": check, "result": result}[sys.argv[1]]()
