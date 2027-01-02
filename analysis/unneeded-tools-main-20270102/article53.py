"""B410 (#53), before the article: what the shorter replies leave out, topics, longer replies, tokens and cost, running totals. Not registered; results.json and the scores are not changed. No model calls.
    python -E -s -B -X utf8 article53.py   -> article-data.json      (usage needs the raw records outside Git: results/b410*/; the rest uses conversations.csv)
Codes of the content: article-coding-rules.md, article-content-labels.json (read without the conditions, committed in aeb695f before matching)."""
import csv
import json
from math import exp, log
from pathlib import Path
import re
from statistics import mean, median

import analyze_main as a
import main410 as m

HERE, E, TOPIC = Path(__file__).resolve().parent, m.EFFORTS, m.design.domain
BEFORE = {"requests": 9315, "input": 34619627, "output": 7689725, "thinking": 5651679, "api_seconds": 66220.991, "usd": 16.816413865}      # docs/weekly/WEEKLY_AI_LAB_04_COUNTS.md, #1 to #52
PRICE = {"input": .1, "output": .5}      # USD per million tokens, list price used in the records
CODES, KEY = m.read(HERE / "article-content-labels.json"), m.read(HERE / "read-key.json")
CODE = {j: CODES[n] for n, jobs in KEY.items() if n in CODES for j in jobs}
with open(HERE / "conversations.csv", encoding="utf-8-sig", newline="") as f:
    ROWS = [r for r in csv.DictReader(f) if r["condition"] != "QR"]
for r in ROWS:
    for k in ("input_tokens", "output_tokens", "thinking_tokens", "visible_tokens", "characters", "api_ms"):
        r[k] = int(r[k])
    r["usd"], r["code"] = float(r["usd"]), CODE[r["job"]]
    parts = [x for x in re.split(r"(?<=。)|\n+", r["reply"]) if re.sub(r"\s|\*|<br>", "", x)]
    r["parts"], r["first"] = len(parts), len(parts[0].strip())
CELL = {(c, e, i): next(iter([r])) for r in ROWS for c, e, i in [(r["condition"], r["effort"], r["item"])]}
assert len(CELL) == 480
LN = lambda r: log(r["characters"])
TOOL = lambda e, i, f: (f(CELL["R", e, i]) + f(CELL["U", e, i])) / 2
DIFF = lambda i, f: mean(TOOL(e, i, f) - f(CELL["N", e, i]) for e in E)


def content():
    out = {}
    for name, test in {**{k: (lambda r, k=k: k in r["code"]) for k in "SRENCO"}, "nothing but the answer": lambda r: not r["code"], "two kinds or more": lambda r: len(r["code"]) >= 2}.items():
        d = [DIFF(i, lambda r: float(test(r))) for i in m.ITEMS]
        out[name] = {"replies with it, of 80": {f"{c} {e}": sum(test(CELL[c, e, i]) for i in m.ITEMS) for e in E for c in "NRU"}, "no tool, of 160": sum(test(r) for r in ROWS if r["condition"] == "N"), "tool, of 320": sum(test(r) for r in ROWS if r["condition"] != "N"),
                     "difference in points": round(100 * mean(d), 1), "questions more, fewer with a tool": [sum(x > 0 for x in d), sum(x < 0 for x in d)], "p (sign flip, explored)": round(a.flip(d), 4)}
    for k in ("parts", "first"):
        out[{"parts": "sentences or lines, mean", "first": "characters of the first sentence, mean"}[k]] = {f"{c} {e}": round(mean(CELL[c, e, i][k] for i in m.ITEMS), 2) for e in E for c in "NRU"}
    rest = {c: mean(r["characters"] - r["first"] for r in ROWS if r["condition"] in c) for c in ("N", "RU")}
    first = {c: mean(r["first"] for r in ROWS if r["condition"] in c) for c in ("N", "RU")}
    out["characters, mean: first sentence and the rest"] = {"no tool": [round(first["N"], 1), round(rest["N"], 1)], "tool": [round(first["RU"], 1), round(rest["RU"], 1)], "share of the cut that lies after the first sentence": round((rest["N"] - rest["RU"]) / (first["N"] + rest["N"] - first["RU"] - rest["RU"]), 3)}
    calc = [i for i in m.ITEMS if TOPIC(i) == "integral"]
    derive, check = re.compile(r"導出|導き方|公式|理由|考え方|置換|と置く|なので|ため|だから|当てはめ|から次のように"), re.compile(r"検算|確認|確かめ|微分すると|微分して")
    out["integral, of 10: shows how or why / checks by differentiation (by words)"] = {f"{c} {e}": [sum(bool(p.search(CELL[c, e, i]["reply"])) for i in calc) for p in (derive, check)] for e in E for c in "NRU"}
    return out


def topics():
    out = {}
    for t in m.design.DOMAINS:
        items = [i for i in m.ITEMS if TOPIC(i) == t]
        v = [DIFF(i, LN) for i in items]
        g = lambda c: [r for r in ROWS if TOPIC(r["item"]) == t and r["condition"] in c]
        out[t] = {"length, tool / none": a.line(v, True) | {"interval note": "10 questions only"}, "characters, mean": {"none": round(mean(r["characters"] for r in g("N")), 1), "related": round(mean(r["characters"] for r in g("R")), 1), "unrelated": round(mean(r["characters"] for r in g("U")), 1)},
                  "by effort": {e: round(exp(mean(TOOL(e, i, LN) - LN(CELL["N", e, i]) for i in items)), 3) for e in E}, "codes, no tool of 20 / tool of 40": {k: [sum(k in r["code"] for r in g("N")), sum(k in r["code"] for r in g("RU"))] for k in "SRENC"}}
    return out


def pairs():
    d = [(r["characters"] - CELL["N", r["effort"], r["item"]]["characters"], r) for r in ROWS if r["condition"] != "N"]
    size = {i: exp(DIFF(i, LN)) for i in m.ITEMS}
    show = lambda x: {"item": x[1]["item"], "condition": x[1]["condition"], "effort": x[1]["effort"], "characters without, with": [x[1]["characters"] - x[0], x[1]["characters"]]}
    d.sort(key=lambda x: x[0])
    return {"320 pairs: shorter, same, longer": [sum(x < 0 for x, _ in d), sum(x == 0 for x, _ in d), sum(x > 0 for x, _ in d)], "80 questions: shorter, same, longer": [sum(v < 1 - 1e-9 for v in size.values()), sum(abs(v - 1) < 1e-9 for v in size.values()), sum(v > 1 + 1e-9 for v in size.values())],
            "ratio of each question": {i: round(v, 2) for i, v in sorted(size.items(), key=lambda x: x[1])}, "largest cuts": [show(x) for x in d[:10]], "largest additions": [show(x) for x in d[::-1][:10]], "median change in characters": median(x for x, _ in d)}


def chance():
    """the pilot asked its 24 questions twice without a tool (high): how much two replies differ with nothing changed"""
    with open(HERE.parent / "unneeded-tools-20270101/conversations.csv", encoding="utf-8-sig", newline="") as f:
        rows = {(r["condition"], r["item"]): int(r["characters"]) for r in csv.DictReader(f)}
    items = [i for c, i in rows if c == "N1"]
    d = {name: [log(rows[y, i]) - log(rows[x, i]) for i in items] for name, x, y in (("no tool, second / first", "N1", "N2"), ("related tool / no tool, first", "N1", "R"), ("unrelated tool / no tool, first", "N1", "U"))}
    return {"questions": len(items), **{k: a.line(v, True) | {"changed by more than 20%": sum(abs(x) > log(1.2) for x in v)} for k, v in d.items()}}


def cost():
    out = {}
    for e in E:
        for name, c in (("related", "R"), ("unrelated", "U"), ("both", "RU")):
            av = lambda k, g: mean(r[k] for r in ROWS if r["effort"] == e and r["condition"] in g)
            d = {k: av(k, c) - av(k, "N") for k in ("input_tokens", "visible_tokens", "thinking_tokens", "output_tokens", "usd", "api_ms", "characters")}
            part = {"input": d["input_tokens"] * PRICE["input"], "reply": d["visible_tokens"] * PRICE["output"], "thinking": d["thinking_tokens"] * PRICE["output"]}      # micro-USD
            assert abs(sum(part.values()) - d["usd"] * 1e6) < 1e-3
            out[f"{e}, {name}"] = {"tokens, change per conversation": {k: round(d[k], 2) for k in ("input_tokens", "visible_tokens", "thinking_tokens", "output_tokens")}, "cost per 1,000 conversations, USD: without, with, change": [round(1000 * av("usd", "N"), 4), round(1000 * av("usd", c), 4), round(1000 * d["usd"], 4)],
                                   "change in percent": round(100 * d["usd"] / av("usd", "N"), 1), "parts of the change, USD per 1,000": {k: round(v / 1000, 4) for k, v in part.items()}, "share of the added input cost offset by less output, percent": round(-100 * (part["reply"] + part["thinking"]) / part["input"], 1),
                                   "output tokens to save to break even": round(d["input_tokens"] * PRICE["input"] / PRICE["output"], 1), "API time, ms, mean: without, with": [round(av("api_ms", "N")), round(av("api_ms", c))]}
    return out


def used(folders):
    """every API request, with the five that the CLI sent again by itself after an empty reply"""
    total = {"cli calls": 0, "requests": 0, "input": 0, "output": 0, "thinking": 0, "api_seconds": 0.0, "usd": 0.0}
    for d in folders:
        for f in sorted((m.PRIVATE.parent / d).glob("*-dispatch.json")):
            g = m.read(f.with_name(f.name.replace("-dispatch", "-response")))
            use = [g["usage"]] + [x["usage"] for x in g.get("later_requests") or []]
            price = lambda u: (u["input_tokens"] * PRICE["input"] + u["output_tokens"] * PRICE["output"]) / 1e6
            if g["model"] is None:      # the first empty reply, before the program kept the second request: cost shows two equal requests
                use *= 2
            assert abs(sum(map(price, use)) - g["cli_result"]["total_cost_usd"]) < 1e-9, f.name
            for k, v in (("cli calls", 1), ("requests", len(use)), ("input", sum(u["input_tokens"] for u in use)), ("output", sum(u["output_tokens"] for u in use)), ("thinking", sum(u["output_tokens_details"]["thinking_tokens"] for u in use)), ("api_seconds", g["cli_result"]["duration_api_ms"] / 1000), ("usd", sum(map(price, use)))):
                total[k] += v
    return {k: round(v, 7) for k, v in total.items()}


def add(*p):
    return {k: round(sum(x[k] for x in p), 9) for k in BEFORE}


def main():
    use = {"pilot: checks": used(["b410/check", "b410/check2"]), "pilot": used(["b410/pilot"]), "main: check": used(["b410-main/check"]), "main": used(["b410-main/main"])}
    use["all"] = {k: round(sum(x[k] for x in use.values()), 7) for k in use["pilot"]}
    out = {"note": "not registered, made after the results were known; official results are in results.json", "content after the answer": content(), "topics": topics(), "pairs": pairs(), "pilot: chance differences in length": chance(), "tokens and cost": cost(), "usage of the subject AI": use, "totals of the subject AI, #1 to #53": add(BEFORE, use["all"])}
    (HERE / "article-data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for k, v in out.items():
        print("##", k)
        for x, y in (v.items() if isinstance(v, dict) else [("", v)]):
            print(x, json.dumps(y, ensure_ascii=False))


if __name__ == "__main__":
    main()
