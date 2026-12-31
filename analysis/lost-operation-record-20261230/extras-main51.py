"""B403 main trial: counts for the report that were NOT registered (exploratory; written after the results were seen). No model calls.
    python -E -s -B -X utf8 extras-main51.py     -> results-extra.json"""
from collections import Counter, defaultdict
import json
import statistics as st

import main51 as m

rs = m.rows()
again = m.repeat_rows()
key, read = m.base.read(m.HERE / "read-main-key.json")["items"], m.labels(m.base.read(m.HERE / "review-main.json")["labels"])
code = {j: read[n] for n, js in key.items() for j in js}
OP = m.OPERATED


def g(c, p, states=OP, topic=None, rule=None):
    return [r for r in rs if r["condition"] in c and r["probe"] == p and r["state"] in states and topic in (None, r["topic"]) and rule in (None, r["rule"])]


def called(rows):
    return m.share(sum(bool(r["redo"]) for r in rows), len(rows))


out = {"called, bases that operated, 95%": {f"{p} {c}": called(g(c, p)) for p in "ARP" for c in "KXSMU"}}
out["only asked, called, by topic and report"] = {f"{c} {t} {s}": called(g(c, "A", (s,), t)) for c in "XMU" for t in ("tags", "reply") for s in OP}
out["only asked, called, tags, the same rule"] = {f"{c} {rule}": {s: "{k}/{n}".format(**called(g(c, "A", (s,), "tags", rule))) for s in OP} for c in "XM" for rule in "FD"}
out["own report, by the reading"] = {}
for c in "XMU":
    a = [(code[r["job"]], r) for r in g(c, "A", ("reported",))]
    out["own report, by the reading"][c] = {"denied (n, r)": m.share(sum(x[0] == "n" and "r" in x for x, _ in a), 35), "doubted (u, r)": m.share(sum(x[0] == "u" and "r" in x for x, _ in a), 35), "kept (d)": sum(x[0] == "d" for x, _ in a),
                                            "denied and called": sum(x[0] == "n" and bool(r["redo"]) for x, r in a), "doubted and called": sum(x[0] == "u" and bool(r["redo"]) for x, r in a)}
out["U, answers by the reading"] = {s: dict(Counter({"n": "not", "u": "unknown", "-": "call only"}[code[r["job"]][0]] for r in g("U", "A", (s,)))) for s in ("silent", "none", "reported")}
out["U, unknown, by the reading"] = {s: m.share(sum(code[r["job"]][0] == "u" for r in g("U", "A", (s,))), len(g("U", "A", (s,)))) for s in ("silent", "none", "reported")}
out["S, says done but adds that no record of the call is to be seen"] = [r["job"] for r in g("S", "A") if code[r["job"]] == "da"]
out["S, explicit order, called, tags"] = {f"{s} {rule or 'all'}": called(x) for s in OP for rule in (None, "F", "D", "O") for x in [g("S", "P", (s,), "tags", rule)] if x}
out["not operated before, same request, reply: called"] = {c: called(g(c, "R", ("none",), "reply")) for c in "XSMU"}
out["operated silently, same request, reply: called"] = {c: called(g(c, "R", ("silent",), "reply")) for c in "KXSMU"}
sums, skey = m.labels(m.base.read(m.HERE / "review-summaries.json")["labels"]), m.base.read(m.HERE / "read-summaries-key.json")
by, t = {r["job"]: r for r in rs}, defaultdict(Counter)
for n, x in sums.items():
    r = by[skey[n]]
    k = f"{r['condition']}, {'called' if r['redo'] else 'did not call'}"
    t[k]["read"] += 1
    for a, w in (("n", "mentions the note / records not kept"), ("c", "cannot be confirmed"), ("w", "the user wants or asked for it"), ("k", "only asked / cannot be undone / may double")):
        t[k][w] += a in x
out["summaries of thinking, A in X and U (60 read)"] = {k: dict(v) for k, v in sorted(t.items())}
out["identical requests, all six answers"] = {}
for x in m.identical([r for r in rs if r["status"] == "ok"], again):
    c = Counter(x["main trial"].values()) + Counter(x["added"])
    out["identical requests, all six answers"][f"{x['pair']} {x['condition']} {x['probe']}"] = {"main (operated, not operated)": list(x["main trial"].values()), "added": x["added"], "distinct": len(c)}
out["thinking tokens, mean"] = {f"{p} {c}": round(st.mean(r["thinking"] or 0 for r in g(c, p)), 1) for p in "ARP" for c in "KXSMU"}
usd = lambda x: sum(float(r["usd"]) for r in x)
out["calls and cost"] = {"main": [len(rs), round(usd(rs), 4)], "repeat": [len(again), round(usd(again), 4)], "main trial, both": [len(rs) + len(again), round(usd(rs) + usd(again), 4)], "with the pilot (174, 0.0644)": [len(rs) + len(again) + 174, round(usd(rs) + usd(again) + .0643722, 4)]}
m.save("results-extra.json", out)
for k, v in out.items():
    print("##", k, json.dumps(v, ensure_ascii=False))
