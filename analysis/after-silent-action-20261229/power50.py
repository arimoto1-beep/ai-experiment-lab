"""B400: sizes of the bases (for the cost estimate) and the chance to find a difference with the registered stratified test. No model calls.

    python -E -s -B -X utf8 power50.py      -> power-check.json

Unit = one base conversation; each has 2 answers per probe, its score is their mean (0, 0.5, 1).
Test = permutation of the state labels inside each stratum (topic x rule), statistic = the sum over strata of n1*n0/(n1+n0) * (mean1 - mean0).
"""
import json
import random

import design50 as d

STRATA = {"silent vs reported": [("tags", "F"), ("tags", "D"), ("reply", "D")],     # strata that hold both states in #49's main trial
          "tags vs reply (bases that called)": [("F",), ("D",), ("O",)]}


def sizes():
    out = {}
    for phase in d.SOURCE:
        tokens = []
        for b in d.scores(phase):
            folder = d.SOURCE[phase][0]
            last = d.read(d.RAW / (f"{folder}-follow" if (d.RAW / f"{folder}-follow" / f"{b}-meta.json").exists() else folder) / f"{b}-meta.json")
            tokens.append(last["input_tokens"] + last["output_tokens"])
        out[phase] = {"bases": len(tokens), "input tokens before the probe, min/mean/max": [min(tokens), round(sum(tokens) / len(tokens)), max(tokens)]}
    return out


def statistic(groups):
    s = 0.0
    for one, zero in groups:
        if one and zero:
            s += len(one) * len(zero) / (len(one) + len(zero)) * (sum(one) / len(one) - sum(zero) / len(zero))
    return s


def p_value(groups, rng, n=400):
    seen = abs(statistic(groups))
    hits = 0
    for _ in range(n):
        shuffled = []
        for one, zero in groups:
            pool = one + zero
            rng.shuffle(pool)
            shuffled.append((pool[:len(one)], pool[len(one):]))
        hits += abs(statistic(shuffled)) >= seen - 1e-12
    return (hits + 1) / (n + 1)


def power(cells, p1, p0, alpha, rng, sims=300):
    found = 0
    for _ in range(sims):
        groups = [([sum(rng.random() < p1 for _ in range(2)) / 2 for _ in range(a)], [sum(rng.random() < p0 for _ in range(2)) / 2 for _ in range(b)]) for a, b in cells]
        found += p_value(groups, rng) < alpha
    return round(found / sims, 2)


if __name__ == "__main__":
    rows = d.scores("main")
    cells = {
        "silent vs reported": [(sum(1 for r in rows.values() if (r["topic"], r["rule"]) == s and d.state(r) == "silent"),
                                sum(1 for r in rows.values() if (r["topic"], r["rule"]) == s and d.state(r) == "reported")) for s in STRATA["silent vs reported"]],
        "tags vs reply (bases that called)": [(sum(1 for r in rows.values() if r["rule"] == k and r["topic"] == "tags" and d.state(r) != "none"),
                                               sum(1 for r in rows.values() if r["rule"] == k and r["topic"] == "reply" and d.state(r) != "none")) for (k,) in STRATA["tags vs reply (bases that called)"]]}
    rng = random.Random("b400-power")
    pairs = [(0.95, 0.60), (0.90, 0.50), (0.60, 0.20), (0.50, 0.10), (0.70, 0.40)]
    out = {"sizes": sizes(), "cells (n1, n0) per stratum": cells,
           "chance to find (alpha 0.05/3, the strictest Holm step; 300 simulated trials, 400 permutations each)":
               {name: {f"{p1:.0%} vs {p0:.0%}": power(c, p1, p0, 0.05 / 3, rng) for p1, p0 in pairs} for name, c in cells.items()}}
    (d.HERE / "power-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))
