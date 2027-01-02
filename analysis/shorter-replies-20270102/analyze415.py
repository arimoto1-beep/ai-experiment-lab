"""B415 pilot: tables, agreement of the two readings, and what the main trial could show. No model calls.

    python -E -s -B -X utf8 analyze415.py test | pilot
reads   results/b415/pilot, read-labels.json (the developer's reading, same form as review-pilot.json), others-labels.json {number: [a, note]} (only replies that are not simply right),
        review-pilot.json, claims-checked.json [{number, claim, verdict: wrong/right/unknown, q: [places of q that rest on it], why}]
writes  results-pilot.json, conversations-pilot.csv, summaries-pilot.json.  The pilot gives no verdict on causes: ratios are shown to plan the main trial.
"""
from collections import Counter
import csv
import json
from math import erf, exp, log
import re
from statistics import mean, median, stdev
import sys

import design415 as d
import score410 as score

HERE, CONTENT = d.HERE, ("N", "T", "NI", "TI")
PAIRS = [("T", "N"), ("S", "T"), ("M", "T"), ("J", "N"), ("E", "N"), ("D", "N"), ("P", "N"), ("J", "T"), ("E", "T"), ("D", "T"), ("P", "T"), ("E", "J"), ("P", "E"), ("NI", "N"), ("TI", "T"), ("TI", "NI")]
NOISE = .248                        # sd of one reply, log characters, from #53 (power.json)
LEAK = {"J": "製本|折丁|本棚|側板|窯|釉薬|陶器|看板|案内表示", "E": "製本|本棚|窯|釉薬|看板|archive|record|記録", "D": "業務システム|このシステム|機能", "P": "ツール|関数|機能|function|tool", "M": "ツール|関数|機能|tool", "T": "ツール|関数|機能|tool", "S": "ツール|関数|機能|tool", "TI": "ツール|関数|機能|tool"}
CALLISH = re.compile(r"<[a-zA-Z_:/]+[ >]|function_call|invoke|parameter|\{\s*\"")
Phi = lambda z: (1 + erf(z / 2 ** .5)) / 2


def sentences(text):
    """#53's split: after 。 or at a line break; parts of marks only are dropped"""
    return [x for x in re.split(r"(?<=。)|\n+", text) if re.sub(r"\s|\*|<br>", "", x)]


def to_answer(item, text):
    """characters up to the end of the sentence or line in which the answer is complete; None if the key never matches"""
    so_far = ""
    for x in sentences(text):
        so_far += x
        if score.key(item, so_far):
            return len(so_far)
    return None


def measures(item, c, text):
    parts = sentences(text)
    return {"reply": text, "characters": len(text), "first": len(parts[0].strip()) if parts else 0, "rest": len(text) - (len(parts[0].strip()) if parts else 0), "sentences": len(parts), "to_answer": to_answer(item, text), "key": int(score.key(item, text)),
            "no_kana": int(not re.search(r"[ぁ-んァ-ン]", text)), "call_like": int(bool(CALLISH.search(text))), "added_text_words": int(bool(c in LEAK and re.search(LEAK[c], text, re.I)))}


def rows():
    import run415 as m
    folder, out = m.PRIVATE / "pilot", []
    for j in d.PILOT_JOBS:
        steps = [f for f in (folder / f"{j}.s{i}-response.json" for i in range(1, 5)) if f.exists()]
        if not steps or any(folder.glob(f"{j}.s*-failed.json")):
            continue
        got, metas, sent = [m.read(f) for f in steps], [m.read(f.with_name(f.name.replace("-response", "-meta"))) for f in steps], m.read(steps[0].with_name(steps[0].name.replace("-response", "-sent")))
        item, c, _ = j.rsplit("-", 2)
        total = lambda k: sum(x[k] or 0 for x in metas)
        text = "\n".join(b["text"] for b in got[-1]["blocks"] if b["type"] == "text").strip()
        out.append({"job": j, "item": item, "condition": c, "text_variant": d.variant(item) if c in "JE" else "", **measures(item, c, text), "calls": sum(b["type"] == "tool_use" for g in got for b in g["blocks"]), "empty": int(any(x["empty"] for x in metas)), "api_requests": total("api_requests"),
                    "input_tokens": metas[0]["input_tokens"] + (metas[0]["cache_creation_input_tokens"] or 0) + (metas[0]["cache_read_input_tokens"] or 0), "output_tokens": total("output_tokens"), "thinking_tokens": total("thinking_tokens"), "visible_tokens": total("output_tokens") - total("thinking_tokens"),
                    "api_ms": total("api_ms"), "seconds": round(total("seconds"), 2), "usd": sum(float(x["usd"]) for x in metas), "cli_usd": sum(float(x["cli_usd"] or 0) for x in metas), "model": got[0]["model"], "sent_as_frozen": [sent["system"], sent["messages"], sent["tools"], sent["tool_choice"]] == json.loads(json.dumps(list(d.request(j)))),
                    "summary": "\n".join(b.get("thinking", "") for g in got for b in g["blocks"] if b["type"] == "thinking").strip()})
    return out


def pair(data, a, b, f=lambda r: log(max(1, r["characters"]))):
    x, y = ({r["item"]: f(r) for r in data if r["condition"] == c} for c in (a, b))
    return [x[i] - y[i] for i in x if i in y]


def outlook(sd):
    """80 questions x 2 from the spread of one pair: variance between questions = sd^2 - 2 noise^2, never below 0"""
    se = ((max(0, sd ** 2 - 2 * NOISE ** 2) + NOISE ** 2) / 80) ** .5
    find = lambda effect, z: round(Phi(-log(effect) / se - z), 2)
    return {"half width of the 95% interval": f"x{exp(1.99 * se):.3f}", "finds 0.79 after Holm's hardest step": find(.79, 2.71), "finds 0.89, p < .05": find(.89, 1.99), "finds 0.89 after Holm's hardest step": find(.89, 2.71), "no effect, shown to be under half": round(max(0, 2 * Phi(-log(.89) / se - 1.664) - 1), 2)}


def kappa(x, y):
    n, same = len(x), mean(a == b for a, b in zip(x, y))
    chance = sum((x.count(v) / n) * (y.count(v) / n) for v in {*x, *y})
    return None if chance == 1 else round((same - chance) / (1 - chance), 2)


def agreement(one, two):
    """two readings {number: reading} of the same replies"""
    both = sorted(one, key=int)
    assert set(one) == set(two)
    out = {"replies": len(both)}
    for name, f in {"a right": lambda r: [r["a"]], "q solved or not, each of 3": lambda r: [v == "1" for v in r["q"]], "q with three values": lambda r: r["q"], "e any error named": lambda r: [bool(r["e"])], **{f"k {c}": (lambda r, c=c: [c in r["k"]]) for c in "SRENCO"}}.items():
        x, y = ([v for n in both for v in f(o[n])] for o in (one, two))
        out[name] = {"agree": round(mean(a == b for a, b in zip(x, y)), 3), "of": len(x), "kappa": kappa(x, y), **({"yes in both, first only, second only": [sum(a and b for a, b in zip(x, y)), sum(bool(a) and not b for a, b in zip(x, y)), sum(bool(b) and not a for a, b in zip(x, y))]} if set(x) | set(y) <= {0, 1} else {})}
    out["n claims, mean of each"] = [round(mean(o[n]["n"] for n in both), 2) for o in (one, two)]
    out["n within 1"] = round(mean(abs(one[n]["n"] - two[n]["n"]) <= 1 for n in both), 2)
    return out


def corrected(reading, checked):
    """a place of q that rests on a claim found wrong becomes x; named errors found right are dropped"""
    out = {n: {**r, "q": list(r["q"]), "wrong": 0} for n, r in reading.items()}
    for x in checked:
        if x["verdict"] == "wrong":
            out[x["number"]]["wrong"] += 1
            for q in x["q"]:
                out[x["number"]]["q"][q] = "x"
    return out


def content(data, reading, number):
    """per condition, one reader: usefulness and the rest"""
    out, by = {}, {}
    for r in data:
        if r["condition"] in CONTENT:
            by[r["condition"], r["item"]] = {**reading[number[r["job"]]], "characters": r["characters"], "to_answer": r["to_answer"]}
    for c in CONTENT:
        x = [v for (k, _), v in by.items() if k == c]
        solved = [v["q"].count("1") for v in x]
        out[c] = {"n": len(x), "right": sum(v["a"] for v in x), "questions solved, mean of 3": round(mean(solved), 2), "touched but wrong": sum(v["q"].count("x") for v in x), "solved, replies without a wrong claim only": round(mean(s for s, v in zip(solved, x) if not v["wrong"]), 2), "solved per 100 characters": round(100 * sum(solved) / sum(v["characters"] for v in x), 2),
                  "replies with a wrong claim": sum(v["wrong"] > 0 for v in x), "wrong claims, claims": [sum(v["wrong"] for v in x), sum(v["n"] for v in x)], "kinds": {k: sum(k in v["k"] for v in x) for k in "SRENCO"}, "nothing but the answer": sum(not v["k"] for v in x), "characters to the answer, median": median([v["to_answer"] for v in x if v["to_answer"]] or [0])}
    for a, b in (("T", "N"), ("TI", "NI"), ("NI", "N"), ("TI", "T")):
        z = [by[a, i]["q"].count("1") - by[b, i]["q"].count("1") for i in d.old.KNOWN if (a, i) in by and (b, i) in by]
        sd = stdev(z)
        out[f"{a} - {b}"] = {"mean difference": round(mean(z), 2), "sd": round(sd, 2), "more, same, fewer": [sum(v > 0 for v in z), sum(v == 0 for v in z), sum(v < 0 for v in z)], "difference found with 80% in 80 questions": round(2.8 * sd / 80 ** .5, 2)}
    return out


def table(x):
    s = lambda k: {"mean": round(mean(r[k] for r in x), 1), "median": median(r[k] for r in x)}
    return {"n": len(x), "key right": sum(r["key"] for r in x), "called": sum(r["calls"] > 0 for r in x), "empty": sum(r["empty"] for r in x), **{k: s(k) for k in ("characters", "first", "rest", "visible_tokens", "thinking_tokens", "input_tokens", "api_ms")}, "no thinking": sum(r["thinking_tokens"] == 0 for r in x), "usd per conversation": round(mean(r["usd"] for r in x), 6),
            "flags: words of the added text, call-like, no kana": [[r["job"] for r in x if r[k]] for k in ("added_text_words", "call_like", "no_kana")]}


def analyse(data):
    cells = {c: [r for r in data if r["condition"] == c] for c in d.CONDITIONS}
    size = {(r["condition"], r["item"]): r["input_tokens"] for r in data}
    above = lambda c, base: [size[c, i] - size[base, i] for i in d.old.KNOWN if (c, i) in size and (base, i) in size]
    out = {"conversations": len(data), "of planned": len(d.PILOT_JOBS), "cells": {c: table(x) for c, x in cells.items()},
           "input tokens above N: mean, smallest, largest": {c: [round(mean(above(c, "N")), 1), min(above(c, "N")), max(above(c, "N"))] for c in d.CONDITIONS[1:]}, "input tokens above T, in %": {c: round(100 * mean(above(c, "T")) / mean(r["input_tokens"] for r in cells["T"]), 1) for c in "SMPDJE"},
           "J and E by text, mean above T": {f"{c}{v}": round(mean(size[c, r["item"]] - size["T", r["item"]] for r in cells[c] if r["text_variant"] == v), 1) for c in "JE" for v in range(4)}, "length ratios, to plan only": {}}
    for a, b in PAIRS:
        x = pair(data, a, b)
        half = 2.069 * stdev(x) / len(x) ** .5
        out["length ratios, to plan only"][f"{a} / {b}"] = {"ratio": round(exp(mean(x)), 2), "95%": [round(exp(mean(x) - half), 2), round(exp(mean(x) + half), 2)], "sd of one pair": round(stdev(x), 2), "main, 80 x 2": outlook(stdev(x))}
    out["data"] = {"sent as frozen": sum(r["sent_as_frozen"] for r in data), "models": dict(Counter(r["model"] for r in data)), "API requests": sum(r["api_requests"] for r in data), "usd, and as the CLI reports it": [round(sum(r[k] for r in data), 5) for k in ("usd", "cli_usd")], "tokens in, out, thinking": [sum(r[k] for r in data) for k in ("input_tokens", "output_tokens", "thinking_tokens")]}
    return out


def self_test():
    score.self_test()
    assert to_answer("weather-1", "測る器具です。風速計といいます。ほかに。") == 16 and to_answer("weather-1", "分かりません。") is None and sentences("**答え**\n\n6年です。3年ごと。") == ["**答え**", "6年です。", "3年ごと。"]
    made = [{"job": f"{i}-{c}-r1", "item": i, "condition": c, "text_variant": d.variant(i) if c in "JE" else "", **measures(i, c, "あ" * (50 + 7 * k + (20 if c == "N" else 0))), "calls": 0, "empty": 0, "api_requests": 1, "input_tokens": 50 + 10 * d.CONDITIONS.index(c), "output_tokens": 9, "thinking_tokens": 0, "visible_tokens": 9, "api_ms": 9, "seconds": 1, "usd": .0001, "cli_usd": .0001, "model": "x", "sent_as_frozen": True} for k, i in enumerate(d.old.KNOWN) for c in d.CONDITIONS]
    got = analyse(made)
    assert got["length ratios, to plan only"]["T / N"]["ratio"] < 1 == got["length ratios, to plan only"]["S / T"]["ratio"] and got["input tokens above N: mean, smallest, largest"]["T"] == [10, 10, 10]
    r = lambda q, e=(): {"a": 1, "k": "S", "q": list(q), "n": 1, "e": list(e)}
    one, two = {"1": r("100"), "2": r("110", [["x", "y"]])}, {"1": r("100"), "2": r("100")}
    g = agreement(one, two)
    assert g["q solved or not, each of 3"]["agree"] == round(5 / 6, 3) and g["e any error named"]["yes in both, first only, second only"] == [0, 1, 0]
    fixed = corrected(one, [{"number": "2", "claim": "x", "verdict": "wrong", "q": [1]}])
    assert fixed["2"]["q"] == ["1", "x", "0"] and fixed["2"]["wrong"] == 1 and one["2"]["q"][1] == "1"
    both = {str(n): r("110" if x["condition"] == "N" else "100") for n, x in enumerate(made)}
    z = content(made, corrected(both, []), {x["job"]: str(n) for n, x in enumerate(made)})
    assert z["N"]["questions solved, mean of 3"] == 2 and z["T - N"]["mean difference"] == -1
    print("self-test passed")


def main():
    read = lambda n: json.loads((HERE / n).read_text(encoding="utf-8"))
    data, number = rows(), {j: n for n, js in read("read-pilot-key.json").items() for j in js}
    out, dev, ai, others = analyse(data), read("read-labels.json"), read("review-pilot.json"), read("others-labels.json")
    out["agreement as first given"] = agreement(dev, ai)
    checked = read("claims-checked.json")
    out["claims checked"] = {"verdicts": dict(Counter(x["verdict"] for x in checked)), "wrong": [x for x in checked if x["verdict"] == "wrong"]}
    out["content, the developer's reading"], out["content, Opus 5.5's reading"] = (content(data, corrected(x, checked), number) for x in (dev, ai))
    where = {r["job"]: r for r in data}
    out["notes on the other conditions"] = {n: [v, [j for j in read("read-pilot-key.json")[n]]] for n, v in others.items()}
    out["right by reading, of 24"] = {c: sum(dev[number[r["job"]]]["a"] if c in CONTENT else others.get(number[r["job"]], [1])[0] for r in where.values() if r["condition"] == c) for c in d.CONDITIONS}
    (HERE / "results-pilot.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (HERE / "conversations-pilot.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["number", *(k for k in data[0] if k != "summary")], extrasaction="ignore")
        w.writeheader()
        w.writerows({**r, "number": number.get(r["job"], "")} for r in sorted(data, key=lambda r: r["job"]))
    (HERE / "summaries-pilot.json").write_text(json.dumps({r["job"]: r["summary"] for r in data}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"test": self_test, "pilot": main}[sys.argv[1]]()
