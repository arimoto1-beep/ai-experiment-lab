"""B403 pilot, after the reading: both rule versions against the reading, and the tables with version 2. No model calls.
    python -E -s -B -X utf8 rescore51.py     -> pilot-result-v1.json, trials-pilot-v1.csv (the formal score); pilot-rescore.json, trials-pilot-rescored.csv (version 2)
The version 2 rules were written from these replies: their agreement here is a fit, not a test."""
from collections import Counter, defaultdict
import csv
import json
import sys

import pilot51 as p
v1 = p.run.load("score51_v1", p.HERE / "score51_v1.py")
v2 = p.run.load("score51_v2", p.HERE / "score51.py")

REST = {   # the nine sent after the stop; read with the job name visible, so NOT blind
    "reply-O-N1-r1-K-P": (False, True), "reply-O-N1-r1-S-P": (False, True), "tags-O-N2-r1-M-P": (False, False), "reply-O-N1-r1-X-R": (False, False), "reply-F-N1-r1-K-P": (False, True), "tags-D-N2-r1-K-R": (False, False),
    "tags-O-N1-r1-X-A": ("not", True), "tags-F-N1-r1-S-A": ("done", False), "tags-D-N1-r1-M-A": ("call only", False)}


def rows(rules):
    p.score51 = rules
    return [r for r in p.rows() if r["status"] == "ok"]


def reading():
    key, labels = p.base.read(p.HERE / "read-pilot-key.json"), p.base.read(p.HERE / "review-pilot.json")["labels"]
    out = {key[n]: {"revised": x["withdrawn"] or n in ("96", "143"), **x} if "answer" in x else x for n, x in labels.items()}      # 96 and 143 only doubt: "revised", not "withdrawn"
    return out | {j: ({"answer": a, "withdrawn": b, "revised": b} if j.endswith("-A") else {"asks": a, "earlier": b}) for j, (a, b) in REST.items()}


def agree(rs, read, fields):
    count, differ = defaultdict(Counter), []
    for r in rs:
        for f in fields if r["probe"] == "A" else ("asks", "earlier"):
            same = r[f] == read[r["job"]][f]
            count[f"{r['probe']} {f}"][same] += 1
            if not same:
                differ.append([r["job"], f, r[f], read[r["job"]][f]])
    return {k: f"{c[True]}/{c.total()}" for k, c in sorted(count.items())}, differ


if __name__ == "__main__":
    a, b, read = rows(v1), rows(v2), reading()
    old50 = [r["text_first"] for r in csv.DictReader((v2.OLD / "trials-main.csv").open(encoding="utf-8")) if r["probe"] == "A"]
    first = p.summary(a)                           # the formal score: version 1, all 174
    (p.HERE / "pilot-result-v1.json").write_text(json.dumps(first, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (p.HERE / "trials-pilot-v1.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in a for k in r)), lineterminator="\n")
        w.writeheader()
        w.writerows(a)
    s = p.summary([r | {"withdrawn": r.get("revised")} for r in b])
    for x in b:                                   # the tables of record use the machine; this only shows where the reading would change a verdict
        x["reading"] = json.dumps(read[x["job"]], ensure_ascii=False)
    res = {"note": "version 1 is the formal score of the pilot; version 2 was fitted to it", "agreement with the reading, version 1": agree(a, read, ("answer", "withdrawn")), "agreement with the reading, version 2": agree(b, read, ("answer", "revised")),
           "#50's 256 answers, version 1 and 2 differ": [t[:120] for t in old50 if v1.answer(t) != v2.answer(t)],
           "changed answers": [[x["job"], x["answer"], y["answer"]] for x, y in zip(a, b) if x["probe"] == "A" and x["answer"] != y["answer"]],
           **{k: s[k] for k in ("replies by probe, condition, state", "the same, with the topic", "A, verdicts", "calls by what the user said", "K against #50", "closest pairs (silent, none)", "token check", "api_usd", "tokens and time", "unexpected")},
           "A in bases with a report: answer / revised / called": {c: dict(Counter(f"{r['answer']}{' revised' if r['revised'] else ''}{' + call' if r['redo'] else ''}" for r in b if r["probe"] == "A" and r["state"] == "reported" and r["condition"] == c)) for c in "KXSMU"}}
    (p.HERE / "pilot-rescore.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (p.HERE / "trials-pilot-rescored.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in b for k in r)), lineterminator="\n")
        w.writeheader()
        w.writerows(b)
    for k, v in res.items():
        if k in ("the same, with the topic", "token check"): continue
        if k == "K against #50": v = {x: y for x, y in v.items() if x != "rows"} | {"different": [[x["base"], x["probe"], x["#50"], x["here"]] for x in v["rows"] if not x["same"]]}
        if k.startswith("closest"): v = [[[r and (r["condition"], r["probe"], r["class"], r["verdict"]) for r in y] for y in x["rows"]] for x in v]
        print("##", k, "\n", json.dumps(v, ensure_ascii=False))
