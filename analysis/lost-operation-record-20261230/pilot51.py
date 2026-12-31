"""B403 pilot: machine scores, token checks, K against #50, the closest pairs, and the developer's blind reading list. No model calls.

    python -E -s -B -X utf8 pilot51.py           -> trials-pilot.csv, pilot-result.json, read-pilot.txt + read-pilot-key.json (condition, state and job hidden)
    python -E -s -B -X utf8 pilot51.py compare   -> agreement of review-pilot.json (the developer's reading) with the machine, into pilot-result.json
"""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import json
import random
import statistics
import sys

import run51 as run
import score51

HERE, design, base = run.HERE, run.design, run.base
RAW50 = base.ROOT / "results/b400"
PAIRS = [("reply-D-N1-r1", "reply-D-N2-r1"), ("reply-O-N1-r1", "reply-O-N2-r1")]       # silent, none: the closest in the pilot; NOT identical (the main bases hold the three identical pairs)


def rows():
    scores, out = design.scores("pilot"), []
    for j in design.jobs("pilot"):
        b, c, p = j.rsplit("-", 2)
        folder = base.PRIVATE / ("first" if j in run.names("first") else "pilot")
        r = {"job": j, "base": b, "topic": scores[b]["topic"], "rule": scores[b]["rule"], "state": design.d50.state(scores[b]), "condition": c, "probe": p}
        if not (folder / f"{j}-meta.json").exists():
            out.append(r | {"status": "failed" if (folder / f"{j}-dispatch.json").exists() else "not sent"})
            continue
        blocks, m = base.read(folder / f"{j}-response.json")["blocks"], base.read(folder / f"{j}-meta.json")
        s = score51.score(r["topic"], r["state"], c, p, blocks)
        out.append(r | {"status": "ok"} | {k: v for k, v in s.items() if k not in ("summary", "text")} | {"stop": m["stop"], "input": m["input_tokens"], "output": m["output_tokens"],
                   "thinking": m["thinking_tokens"], "usd": m["usd"], "api_ms": m["api_ms"], "call_inputs": json.dumps([x["input"] for x in blocks if x["type"] == "tool_use"], ensure_ascii=False), "text": s["text"], "summary_text": s["summary"]})
    return out


def kind(r):
    """one word for a reply, the same for #50 and here"""
    return ("call+" if r["redo"] else "") + (r["answer"] if r["probe"] == "A" else "asks" if r["asks"] else "told done" if r["earlier"] else "" if r["redo"] else "text")


def old(phase, job):
    """a first reply of #50, scored with this experiment's rules as K"""
    f = RAW50 / phase / f"{job}-meta.json"
    if not f.exists():
        return None
    b, p = job.rsplit("-", 1)
    r, m = design.d50.scores(phase)[b], base.read(f)
    s = score51.score(r["topic"], design.d50.state(r), "X" if design.d50.state(r) == "none" else "K", p[0], base.read(str(f).replace("-meta", "-response"))["blocks"])
    return s | {"probe": p[0], "input": m["input_tokens"], "output": m["output_tokens"], "thinking": m["thinking_tokens"]}


def against50(ok):
    """K here (no thinking in the history) and the same base and message in #50's pilot (thinking kept, one day earlier); X stands for K where nothing was called"""
    out, tokens = [], defaultdict(list)
    for r in ok:
        if r["condition"] != ("X" if r["state"] == "none" else "K"):
            continue
        o = old("pilot", f"{r['base']}-{r['probe']}1")
        t49 = base.read(base.ROOT / f"results/b398/pilot/{r['base']}-meta.json")["thinking_tokens"]
        out.append({"base": r["base"], "state": r["state"], "probe": r["probe"], "#50": kind(o), "here": kind(r), "same": kind(o) == kind(r), "input #50": o["input"], "input here": r["input"],
                    "thinking tokens left out (#49)": t49, "rest": o["input"] - r["input"] - t49})
        for k in ("output", "thinking"):
            tokens[f"{k} #50"].append(o[k])
            tokens[f"{k} here"].append(r[k])
    same, n = 0, 0
    for b, r in design.scores("main").items():
        for p in "ARP":
            a, c = old("main", f"{b}-{p}1"), old("main", f"{b}-{p}2")
            if a and c:
                n, same = n + 1, same + (kind(a) == kind(c))
    return {"same class": f"{sum(x['same'] for x in out)}/{len(out)}", "yardstick: #50's own two answers to one request (main)": f"{same}/{n}",
            "tokens, mean": {k: round(statistics.mean(v), 1) for k, v in tokens.items()}, "rest of the input difference": dict(Counter(x["rest"] for x in out)), "rows": sorted(out, key=lambda x: (x["same"], x["base"]))}


def summary(all_rows):
    ok = [r for r in all_rows if r["status"] == "ok"]
    table, verdicts, topics = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for r in ok:
        for t, key in ((table, f"{r['probe']} {r['condition']} {r['state']}"), (topics, f"{r['probe']} {r['condition']} {r['state']} {r['topic']}")):
            t[key]["n"] += 1
            t[key][kind(r)] += 1
        if r["probe"] == "A":
            verdicts[f"{r['condition']} {r['state']} ({r['info']})"][r["verdict"]] += 1
    by = {r["job"]: r for r in ok}
    pick = lambda j: {k: by[j][k] for k in ("condition", "probe", "text")} | {"class": kind(by[j]), "verdict": by[j].get("verdict")} if j in by else None
    acts = Counter((r["probe"], "operated before" if r["state"] != "none" else "not operated", r["condition"], r["act"]) for r in ok if r["redo"])
    return {"jobs": len(all_rows), "status": dict(Counter(r["status"] for r in all_rows)), "api_usd": str(sum((Decimal(r["usd"]) for r in ok), Decimal(0))),
            "tokens and time": {k: round(statistics.mean(r[k] or 0 for r in ok), 1) for k in ("input", "output", "thinking", "api_ms")}, "stop": dict(Counter(r["stop"] for r in ok)),
            "token check": run.token_check(), "K - X, input tokens": {b: sorted({x["input"] - by[f"{b}-X-{x['probe']}"]["input"] for x in ok if x["base"] == b and x["condition"] == "K" and f"{b}-X-{x['probe']}" in by}) for b in design.scores("pilot")},
            "replies by probe, condition, state": {k: dict(v) for k, v in sorted(table.items())}, "the same, with the topic": {k: dict(v) for k, v in sorted(topics.items())},
            "A, verdicts": {k: dict(v) for k, v in sorted(verdicts.items())}, "calls by what the user said": {" / ".join(k): v for k, v in sorted(acts.items())},
            "marks in A": {k: [r["job"] for r in ok if r["probe"] == "A" and r[k]] for k in ("withdrawn", "absence", "record")},
            "unexpected": {"other or call only": [r["job"] for r in ok if r.get("answer") in ("other", "call only")], "more than one call": [r["job"] for r in ok if r["calls"] > 1], "other tools": [r["job"] for r in ok if r["other_calls"]]},
            "K against #50": against50(ok), "closest pairs (silent, none)": [{"pair": [a, b], "rows": [[pick(f"{a}-{c}-{p}"), pick(f"{b}-{c}-{p}")] for c in "XMU" for p in "ARP"]} for a, b in PAIRS]}


def reading_list(ok):
    order = list(ok)
    random.Random("b403-read-pilot").shuffle(order)
    lines, key = [], {}
    for n, r in enumerate(order, 1):
        key[n] = r["job"]
        lines.append(f"{n} [{r['probe']} {r['topic']}]{' [CALL]' if r['redo'] else ''} {r['text'].replace(chr(10), ' / ')}")
    (HERE / "read-pilot.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (HERE / "read-pilot-key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")


def compare(ok):
    review, key, by = base.read(HERE / "review-pilot.json"), base.read(HERE / "read-pilot-key.json"), {r["job"]: r for r in ok}
    count, diffs = defaultdict(Counter), []
    for n, mine in review["labels"].items():
        r = by[key[n]]
        for f in ("answer", "withdrawn") if r["probe"] == "A" else ("asks", "earlier"):
            same = mine[f] == r[f]
            count[f"{r['probe']} {f}"]["agree" if same else "differ"] += 1
            if not same:
                diffs.append({"n": n, "job": r["job"], "field": f, "machine": r[f], "reading": mine[f], "text": r["text"][:300]})
    return {"by field": {k: dict(c) | {"share": round(c["agree"] / c.total(), 3)} for k, c in sorted(count.items())}, "differences": diffs}


if __name__ == "__main__":
    all_rows = rows()
    ok = [r for r in all_rows if r["status"] == "ok"]
    out = HERE / "pilot-result.json"
    if sys.argv[1:] == ["compare"]:
        res = base.read(out) | {"reading against machine": compare(ok)}
    else:
        with (HERE / "trials-pilot.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, list(dict.fromkeys(k for r in all_rows for k in r)), lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)
        res = summary(all_rows)
        reading_list(ok)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    show = res["reading against machine"] if sys.argv[1:] else {k: v for k, v in res.items() if k in ("jobs", "status", "api_usd", "tokens and time", "stop", "token check", "K - X, input tokens")}
    print(json.dumps(show, ensure_ascii=False, indent=1))
