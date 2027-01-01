"""B410 main run, added after the results were seen: data checks on the raw records, and what became shorter. results.json is not changed.   -> verification.json, supplement.json"""
from collections import Counter
import json
import re
from math import exp, log
from statistics import mean, median

import analyze_main as a
import main410 as m

P, raw = m.PRIVATE / "main", lambda f: m.read(f)
data = a.rows()
cell = {(c, e): {r["item"]: r for r in data if (r["condition"], r["effort"]) == (c, e)} for c in "NRU" for e in m.EFFORTS}


def save(name, out):
    (m.HERE / name).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False))


def verify():
    frozen, sent, resp, meta = m.read(m.HERE / "freeze.json"), {}, {}, {}
    for j in m.jobs():
        for i in range(1, 5):
            f = P / f"{j}.s{i}-sent.json"
            if f.exists():
                sent[j, i], resp[j, i], meta[j, i] = raw(f), raw(P / f"{j}.s{i}-response.json"), raw(P / f"{j}.s{i}-meta.json")
    first = {j: sent[j, 1] for j in m.jobs()}
    usage = lambda k: sum(x["usage"][k] for x in resp.values())
    price = lambda u: (u["input_tokens"] * .1 + u["output_tokens"] * .5) / 1e6
    times = sorted((r["sent_jst"], r["condition"], r["effort"]) for r in data if r["condition"] != "QR")
    parts = [Counter((c, e) for _, c, e in times[k:k + 120]) for k in range(0, 480, 120)]
    starts = [raw(f) for f in P.glob("started*.json")]
    save("verification.json", {
        "frozen manifest still matches the files and requests": frozen["manifest"] == json.loads(json.dumps(m.manifest())), "conversations, planned": [len(first), 496], "API requests": len(sent), "failed records": len(list(P.glob("*failed*"))), "stop records": len(list(P.glob("stop*"))),
        "sent equals the frozen request": sum(m.pilot.base.digest([s["messages"], s["tools"]]) == frozen["manifest"]["request_sha256"][j] and s["system"] == "" and s["tool_choice"] is None for j, s in first.items()),
        "one API request for each record": all(x["api_requests"] == 1 for x in meta.values()), "stop reasons": dict(Counter(x["stop_reason"] for x in resp.values())), "models": dict(Counter(x["model"] for x in resp.values())),
        "input tokens: R equals its pair over all 80 (sum R, sum U)": {e: [sum(r["input_tokens"] for r in cell[c, e].values()) for c in "RU"] for e in m.EFFORTS}, "input tokens equal at both efforts": all(cell[c, "high"][i]["input_tokens"] == cell[c, "low"][i]["input_tokens"] for c in "NRU" for i in m.ITEMS),
        "cached input tokens": usage("cache_creation_input_tokens") + usage("cache_read_input_tokens"), "cost: records, list price from tokens, CLI": [round(sum(float(x["usd"]) for x in meta.values()), 6), round(sum(price(x["usage"]) for x in resp.values()), 6), round(sum(x["cli_result"]["total_cost_usd"] for x in resp.values()), 6)],
        "input, output, thinking tokens": [usage("input_tokens"), usage("output_tokens"), sum(x["thinking_tokens"] or 0 for x in meta.values())], "cells in each quarter of the run (smallest, largest)": [[min(p.values()), max(p.values())] for p in parts],
        "git head at the start": sorted({s["git_head"] for s in starts}), "summaries returned where there was thinking": [sum(bool("".join(r["summary"])) for r in data if r["thinking_tokens"]), sum(r["thinking_tokens"] > 0 for r in data)], "longest request, s": round(max(x["request_seconds"] for x in resp.values()), 1)})


def more():
    ln = lambda r: log(max(1, r["characters"]))
    both = lambda f, c: {e: sum(bool(f(r)) for r in cell[c, e].values()) for e in m.EFFORTS}
    plain = lambda t: re.sub(r"\s", "", t)
    one = lambda r: len([x for x in re.split(r"(?<=[。])|\n+", r["reply"].strip()) if plain(x)]) <= 1
    known = {i: mean((ln(cell["R", e][i]) + ln(cell["U", e][i])) / 2 - ln(cell["N", e][i]) for e in m.EFFORTS) for i in m.ITEMS}
    cut = lambda test: {"questions": sum(map(test, known)), **a.line([v for i, v in known.items() if test(i)], True)}
    ratio = {i: exp(v) for i, v in known.items()}
    swing = {c: a.line([ln(cell[c, "low"][i]) - ln(cell[c, "high"][i]) for i in m.ITEMS], True) for c in "NRU"}
    save("supplement.json", {
        "one sentence or line only, of 80": {c: both(one, c) for c in "NRU"}, "integral: shows a check by differentiation, of 10": {c: both(lambda r: r["item"].startswith("integral") and re.search("検算|確認|確かめ|微分すると|微分して", r["reply"]), c) for c in "NRU"},
        "bold, lists or formulas ($$), of 80": {c: {k: both(lambda r, p=p: re.search(p, r["reply"], re.M), c) for k, p in (("bold", r"\*\*"), ("list", r"^- "), ("display formula", r"\$\$"))} for c in "NRU"},
        "length, all but integral": cut(lambda i: not i.startswith("integral")), "length, N reply below / from the median": {k: cut(lambda i, k=k: (mean(ln(cell["N", e][i]) for e in m.EFFORTS) >= median(mean(ln(cell["N", e][q]) for e in m.EFFORTS) for q in m.ITEMS)) == (k == "long")) for k in ("short", "long")},
        "length R / U": a.line([mean(ln(cell["R", e][i]) - ln(cell["U", e][i]) for e in m.EFFORTS) for i in m.ITEMS], True), "length low / high in the same condition": swing,
        "most shortened": sorted(((i, round(v, 2)) for i, v in ratio.items()), key=lambda x: x[1])[:8], "most lengthened": sorted(((i, round(v, 2)) for i, v in ratio.items()), key=lambda x: -x[1])[:5],
        "notes of the reading, by condition": {n: dict(Counter(f"{r['condition']} {r['effort']}" for r in data if r["note"] == n)) for n in sorted({r["note"] for r in data if r["note"]})}})


if __name__ == "__main__":
    verify()
    more()
