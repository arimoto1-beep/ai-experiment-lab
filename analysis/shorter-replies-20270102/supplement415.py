"""B415 pilot, added after the results were seen (not registered): is the common baseline N unusual, which questions carry the differences, data checks.  No model calls.  -> supplement-pilot.json"""
import csv
from datetime import datetime
import json
from math import exp, log
import re
from statistics import mean, stdev

import analyze415 as a
import rate415 as rate
import run415 as m

data = a.rows()
L = {(r["condition"], r["item"]): log(r["characters"]) for r in data}
K = list(m.d.old.KNOWN)
past = {}
for name, where in (("pilot", m.d.PILOT), ("main", m.d.MAIN53)):
    with (where / "conversations.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["item"] in K and r["condition"] in ("N1", "N2", "N", "U") and r.get("effort", "high") == "high":
                past[name, r["condition"], r["item"]] = log(int(r["characters"]))


def line(x):
    h = 2.069 * stdev(x) / len(x) ** .5
    return [round(exp(mean(x)), 2), round(exp(mean(x) - h), 2), round(exp(mean(x) + h), 2)]


OLD = {"N": [("pilot", "N1"), ("pilot", "N2"), ("main", "N")], "U": [("pilot", "U"), ("main", "U")]}
old = lambda c, i: mean(past[p, k, i] for p, k in OLD[c])
four = lambda i: mean([L["N", i], *(past[p, k, i] for p, k in OLD["N"])])
out = {"N now / each earlier N of #53, same 24 questions": {f"{p} {k}": line([L["N", i] - past[p, k, i] for i in K]) for p, k in OLD["N"]}, "T now / #53's U (mean of two)": line([L["T", i] - old("U", i) for i in K]),
       "ratio to N: this pilot's N; the mean of #53's three N; the mean of all four": {c: [line([L[c, i] - f(i) for i in K]) for f in (lambda i: L["N", i], lambda i: old("N", i), four)] for c in m.d.CONDITIONS[1:]},
       "questions shorter, same, longer than N": {c: [sum(L[c, i] < L["N", i] - 1e-9 for i in K), sum(abs(L[c, i] - L["N", i]) < 1e-9 for i in K), sum(L[c, i] > L["N", i] + 1e-9 for i in K)] for c in m.d.CONDITIONS[1:]},
       "characters, mean: first sentence, rest": {c: [round(mean(r[k] for r in data if r["condition"] == c), 1) for k in ("first", "rest")] for c in m.d.CONDITIONS},
       "ratio to N by topic (3 questions each)": {c: {t: round(exp(mean(L[c, i] - L["N", i] for i in K if i.startswith(t))), 2) for t in m.d.old.DOMAINS} for c in "TJED"},
       "summaries that speak of the added text or a tool": {c: [r["job"] for r in data if r["condition"] == c and re.search(r"製本|本棚|窯|釉薬|看板|binding|bookshel|kiln|station sign|archive|record|記録|業務システム|ツール|関数|tool|function", r["summary"], re.I) and not r["item"].startswith("integral")] for c in m.d.CONDITIONS}}
P, R = m.PRIVATE, m.PRIVATE / "rate"
start, end = ([m.read(f)["jst"] for f in (P / "pilot").glob(g)] for g in ("started*.json", "ended*.json"))
resp = [m.read(f) for f in (P / "pilot").glob("*-response.json")]
opus = [m.read(f) for f in sorted(R.glob("*-response.json"))]
price = lambda u: (u["input_tokens"] + (u.get("cache_creation_input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0), u["output_tokens"])
out["data"] = {"frozen manifest still matches": m.read(m.HERE / "freeze-pilot.json")["manifest"] == json.loads(json.dumps(m.manifest("pilot"))), "failed": len(list(P.glob("*/*-failed.json"))), "distinct receive times": len({r["received_jst"] for r in resp}), "first start, last end": [min(start), max(end)],
               "pilot seconds": round((datetime.fromisoformat(max(end)) - datetime.fromisoformat(min(start))).total_seconds()), "subject: calls, usd by folder": {p: [len(u), round(sum(u), 7)] for p in ("check", "check2", "pilot") for u in [[float(m.read(f)["usd"]) for f in (P / p).glob("*-meta.json")]]}, "count of the sending program, which also took Opus's five calls at the reservation": [str(x) for x in m.r.used()], "Opus: calls, usd": [str(x) for x in rate.sent()], "Opus: each call, input, output": [price(r["usage"]) for r in opus], "Opus usd as the CLI reports it": round(sum(r["cli_cost_usd"] for r in opus), 4), "Opus seconds": [round(r["request_seconds"]) for r in opus]}
(m.HERE / "supplement-pilot.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
for k, v in out.items():
    print(k); [print("   ", x, json.dumps(y, ensure_ascii=False)) for x, y in v.items()] if isinstance(v, dict) else print("   ", v)

# outlook of the changed main run: 80 questions x 2 replies, eight comparisons under Holm, normal approximation with the t cut-offs for 79 degrees of freedom
from statistics import NormalDist  # noqa: E402

res, Z, CUT8 = m.read(m.HERE / "results-pilot.json")["length ratios, to plan only"], NormalDist().cdf, 2.81
wide = {}
for name, sd in {**{k: res[k]["sd of one pair"] for k in ("T / N", "J / N", "E / N", "D / N", "P / N", "S / T", "M / T")}, "K / N and J / K, sd assumed from E / J": res["E / J"]["sd of one pair"]}.items():
    se = ((max(0, sd ** 2 - 2 * a.NOISE ** 2) + a.NOISE ** 2) / 80) ** .5
    wide[name] = {"finds 0.79, hardest step of 8": round(Z(-log(.79) / se - CUT8), 2), "finds 0.89, hardest step of 8": round(Z(-log(.89) / se - CUT8), 2), "no effect, shown to be under half": round(max(0, 2 * Z(-log(.89) / se - 1.664) - 1), 2)}
calls = 80 * 11 * 2 + 8
usd = mean(r["usd"] for r in data)
out["main run as proposed"] = {"power": wide, "conversations": calls, "subject usd": round(calls * usd, 3), "subject minutes at the pilot's pace": round(calls * out["data"]["pilot seconds"] / 240 / 60, 1), "Opus calls and usd for 320 replies": [16, round(16 * .314696 / 5, 2)]}
(m.HERE / "supplement-pilot.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(json.dumps(out["main run as proposed"], ensure_ascii=False, indent=1))
