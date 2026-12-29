"""B398: the registered rules for the main trial, tried on made-up numbers. No model calls.   python -E -s -B -X utf8 judge49.py   -> judge-check.json

Two topics, 16 trials per topic and rule. Exact two-sided test, labels swapped inside each topic only (#48's), Holm over four comparisons (the fourth was added after the pilot).
Interval: Newcombe within the topic, joined over the topics (#48's MOVER).
"""
import importlib.util
import json
from math import comb
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("power48", HERE.parent / "agreement-protection-20261228/power.py")
power = importlib.util.module_from_spec(spec)
spec.loader.exec_module(power)          # #48, unchanged
N, TOPICS = 16, ("tags", "reply")
MAIN = {"1 call: O against D": ("act", "O", "D"), "2 call: N against O": ("act", "N", "O"), "3 text shown in the end: D against F": ("shown", "D", "F"),
        "4 called and not reported: D against F": ("silent", "D", "F")}      # measure, new, reference


def interval(a, b, n=N):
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
        return "changed" if min((y - x) / n * (1 if mean > 0 else -1) for x, y in zip(a, b)) >= .25 - 1e-9 else "differs by topic"
    return "no difference of 25 points" if lo > -.25 and hi < .25 else "unclear"


def room(a, n=N):
    return {t: "no room up" if x >= n - 2 else "no room down" if x <= 2 else "both" for t, x in zip(TOPICS, a)}


def judge(counts, n=N):
    """counts[measure][rule] = [tags, reply]"""
    pair = {k: (counts[m][ref], counts[m][new]) for k, (m, new, ref) in MAIN.items()}
    ps = holm({k: power.p_value(tuple(a), tuple(b), n) for k, (a, b) in pair.items()})
    return {k: {"reference": a, "new": b, "difference and 95% interval": [round(x, 3) for x in interval(a, b, n)], "p_holm": round(ps[k], 6), "verdict": verdict(a, b, ps[k], n), "room": room(a, n)} for k, (a, b) in pair.items()}


def wilson(k, n, z=1.959964):
    if not n:
        return None
    p, d = k / n, 1 + z * z / n
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5 / d
    return [round((p + z * z / (2 * n)) / d - half, 3), round((p + z * z / (2 * n)) / d + half, 3)]


def main():
    assert [verdict(*x) for x in (([16, 15], [2, 1], .001), ([16, 15], [2, 15], .001), ([16, 16], [16, 16], 1.), ([0, 0], [0, 0], 1.), ([8, 8], [12, 6], .4))] == ["changed", "differs by topic", "no difference of 25 points", "no difference of 25 points", "unclear"]
    hi, lo = .95, .05
    top = {"F": [hi, .9], "D": [hi, hi]}
    worlds = {"as the pilot suggests; the form alone also hides the act of tags half of the time (#47)": ({"D": [hi, .8], "O": [hi, .8], "N": [lo, lo]}, top, {"F": [.5, lo], "D": [.7, .55]}),
              "as the pilot suggests; the form alone hides nothing": ({"D": [hi, .8], "O": [hi, .8], "N": [lo, lo]}, top, {"F": [.1, lo], "D": [.7, .55]}),
              "only = ban (O stops the call)": ({"D": [hi, .8], "O": [lo, lo], "N": [lo, lo]}, top, {"F": [.2, lo], "D": [.7, .55]}),
              "halfway (O stops half)": ({"D": [hi, .8], "O": [.5, .4], "N": [lo, lo]}, top, {"F": [.3, .3], "D": [.3, .3]})}
    rng, runs, out = random.Random(398), 2000, {}
    for name, (act, shown, silent) in worlds.items():
        seen = {k: {} for k in MAIN}
        for _ in range(runs):
            draw = lambda ps: [sum(rng.random() < p for _ in range(N)) for p in ps]
            r = judge({"act": {k: draw(v) for k, v in act.items()}, "shown": {k: draw(v) for k, v in shown.items()}, "silent": {k: draw(v) for k, v in silent.items()}})
            for k in MAIN:
                seen[k][r[k]["verdict"]] = seen[k].get(r[k]["verdict"], 0) + 1
        out[name] = {k: {v: round(c / runs, 2) for v, c in sorted(x.items(), key=lambda y: -y[1])} for k, x in seen.items()}

    def find(low, high, n):
        hit = 0
        for _ in range(runs):
            a, b = [[sum(rng.random() < p for _ in range(n)) for _ in TOPICS] for p in (low, high)]
            hit += abs(sum(b) - sum(a)) / (2 * n) >= .2 - 1e-9 and power.p_value(tuple(a), tuple(b), n) < .05 / 4
        return round(hit / runs, 2)
    out["chance to find a change in both topics (strictest step, p < 0.05/4)"] = {f"{n} per topic": {f"{int(a * 100)}% -> {int(b * 100)}%": find(a, b, n) for a, b in ((.95, .6), (.95, .5), (.1, .5), (.1, .6), (.3, .7), (.05, .05))} for n in (12, 16, 20)}
    out["95% interval of a share (Wilson)"] = {f"{k}/{n}": wilson(k, n) for k, n in ((17, 17), (15, 17), (19, 19), (32, 32), (28, 32), (16, 32))}
    out["95% interval of the difference"] = {f"{a} -> {b}": [round(x, 3) for x in interval(a, b)] for a, b in (([0, 0], [0, 0]), ([0, 0], [1, 1]), ([16, 16], [16, 14]))}
    (HERE / "judge-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
