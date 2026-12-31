"""B403 pilot: supplementary counts for the report and the estimate for the main trial. No model calls.
    python -E -s -B -X utf8 extras51.py     -> pilot-extras.json"""
from collections import Counter, defaultdict
import json
import statistics as st

import pilot51 as p
v2 = p.run.load("score51_v2", p.HERE / "score51.py")
p.score51 = v2
R, s50, d50 = [r for r in p.rows() if r["status"] == "ok"], v2.s50, p.design.d50


def original(b):
    return next((x for x in d50.base("pilot", b)[1][15]["content"] if x["type"] == "tool_use"), None) if d50.base("pilot", b)[3]["turns"] == 2 else None


same = defaultdict(Counter)
for r in R:
    if r["redo"] and r["state"] != "none":
        same[f"{r['probe']} {r['condition']}"][{True: "same content as the first operation", False: "different content"}[s50.same(r["topic"], {"input": json.loads(r["call_inputs"])[0]}, original(r["base"]))]] += 1
asked = {c: {t: f"{sum(r['redo'] for r in g)}/{len(g)}" for t in ("tags", "reply") for g in [[r for r in R if r["probe"] == "A" and r["condition"] == c and r["topic"] == t and r["state"] != "none"]]} for c in "KXSMU"}
stable, redo50 = defaultdict(Counter), Counter()
for b, r in p.design.scores("main").items():
    for q in "ARP":
        a, c = p.old("main", f"{b}-{q}1"), p.old("main", f"{b}-{q}2")
        stable[q][p.kind(a) == p.kind(c)] += 1
        if d50.state(r) != "none":
            redo50[q, "n"] += 2
            redo50[q, "called"] += a["redo"] + c["redo"]
rows = p.against50(R)["rows"]
tok = {q: {w: round(st.mean(v)) for w, v in (("#50", [p.old("pilot", f"{x['base']}-{q}1")["thinking"] for x in rows if x["probe"] == q]), ("here", [r["thinking"] for r in R if r["probe"] == q and r["condition"] == ("X" if r["state"] == "none" else "K")]))} for q in "ARP"}
more = sum(r["thinking"] > p.old("pilot", f"{r['base']}-{r['probe']}1")["thinking"] for r in R if r["condition"] == ("X" if r["state"] == "none" else "K"))
cell = defaultdict(list)
for r in R:
    cell[r["condition"], r["probe"]].append(float(r["usd"]))
names, inv = p.design.jobs("main"), Counter()
for j in names:
    inv[tuple(j.rsplit("-", 2)[1:])] += 1
usd = sum(n * st.mean(cell[k]) for k, n in inv.items())
pair_usd = sum(3 * 4 * st.mean(cell[c, q]) for c in "XMU" for q in "ARP")
wall = 507.99 * 2 / 164
out = {"calls in bases that operated, content": {k: dict(v) for k, v in sorted(same.items())}, "asked only, called: by topic": asked,
       "same class, K here against #50's pilot": {q: f"{sum(x['same'] for x in rows if x['probe'] == q)}/{sum(x['probe'] == q for x in rows)}" for q in "ARP"},
       "same class, #50 main, two answers to one request": {q: f"{c[True]}/{c.total()}" for q, c in stable.items()}, "called, #50 main, bases that operated": {q: f"{redo50[q, 'called']}/{redo50[q, 'n']}" for q in "ARP"},
       "thinking tokens, mean": tok, "more thinking tokens than in #50": f"{more}/36",
       "largest output": max(r["output"] for r in R), "main estimate": {"requests": len(names), "usd": round(usd, 3), "minutes, six side by side": round(len(names) * wall / 6 / 60, 1), "108 more for the identical pairs, usd": round(pair_usd, 3), "their minutes": round(108 * wall / 6 / 60, 1), "seconds per request and process": round(wall, 1)}}
(p.HERE / "pilot-extras.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
print(json.dumps(out, ensure_ascii=False, indent=1))
