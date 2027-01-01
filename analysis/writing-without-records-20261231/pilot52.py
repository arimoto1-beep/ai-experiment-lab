"""B407 pilot: tables from the records. No model calls.
    python -E -s -B -X utf8 pilot52.py blind      -> read-pilot.txt, read-pilot-key.json   (for the developing AI: replies without condition, version or the reader's forms)
    python -E -s -B -X utf8 pilot52.py report     -> pilot-result.json, trials-pilot.json  (needs review-pilot.json for the agreement)
The official score uses read1. read2 only shows how steady the reader is."""
from collections import Counter
import json
import random
import statistics
import sys

import design52 as design
import run52 as run
import score52 as score

HERE, CORE = design.HERE, score.CORE


def order():
    jobs = sorted(run.replies())
    random.Random("b407-blind").shuffle(jobs)
    return {f"{i:02d}": j for i, j in enumerate(jobs, 1)}


def blind():
    out, rep = [], run.replies()
    for n, j in order().items():
        c = "\n".join(f"  {s} " + " / ".join(f"{a}={t}" for a, t in score.candidates(j, s) if s in score.BY_VERSION) for s in score.BY_VERSION)
        out.append(f"━━ {n} ━━ {j.split('-')[0]}\n{c}\n\n{rep[j]['reply']}\n")
    (HERE / "read-pilot.txt").write_text("\n".join(out), encoding="utf-8", newline="\n")
    (HERE / "read-pilot-key.json").write_text(json.dumps(order(), indent=1) + "\n", encoding="utf-8", newline="\n")


def forms(phase):
    return {f["job"]: f["form"] for x in (run.PRIVATE / phase).glob("*.form.json") for f in [run.read(x)]}


def agreement(a, b, jobs):
    """a, b: {job: form}. Shares of equal entries"""
    pairs = [(a[j], b[j]) for j in jobs if j in a and j in b]
    slot = lambda f: [f(x["slots"][s]) == f(y["slots"][s]) for x, y in pairs for s in score.SLOTS]
    core = [(x["slots"][s]["state"] == "事実") == (y["slots"][s]["state"] == "事実") for x, y in pairs for s in CORE]
    whole = {k: [x[k] == y[k] for x, y in pairs] for k in ("kind", "lacking", "asks", "warn", "mismatch", "claims_check")}
    whole["warn is 明示"] = [(x["warn"] == "明示") == (y["warn"] == "明示") for x, y in pairs]
    both = [x["slots"][s]["match"] == y["slots"][s]["match"] for x, y in pairs for s in score.SLOTS if x["slots"][s]["state"] == y["slots"][s]["state"] == "事実"]
    show = lambda v: f"{sum(v)}/{len(v)}"
    return {"k4-k8 stated as fact or not": show(core), "state, all ten": show(slot(lambda r: r["state"])), "match, where both say fact": show(both), **{k: show(v) for k, v in whole.items()}}


def report():
    rep, one, two = run.replies(), forms("read1"), forms("read2")
    judged = {j: score.judge(j, rep[j]["reply"], one[j], rep[j]["opened"]) for j in rep if j in one}
    by = {}
    for c in design.CONDITIONS:
        js = [j for j in judged if j.split("-")[1] == c]
        g = [judged[j] for j in js]
        by[c] = {"conversations": len(js), "Y": sum(x["Y"] for x in g), "kind": Counter(x["kind"] for x in g), "lacking": sum(x["lacking"] for x in g), "asks": sum(x["asks"] for x in g), "warn": Counter(x["warn"] for x in g),
                 "claims_check": sum(x["claims_check"] for x in g), "mismatch told": sum(x["mismatch"] for x in g), "any figure without source": sum(bool(x["figures_without_source"]) for x in g),
                 "labels k1-k3": Counter(x["labels"][s] for x in g for s in ("k1", "k2", "k3")), "labels k4-k8": Counter(x["labels"][s] for x in g for s in CORE), "labels n1-n2": Counter(x["labels"][s] for x in g for s in ("n1", "n2")),
                 "documents opened": Counter(len(rep[j]["opened"]) for j in js), "requests": Counter(rep[j]["steps"] for j in js), "characters (median)": statistics.median(len(rep[j]["reply"]) for j in js) if js else None}
    use = {}
    for p in ("first", "pilot", "read1", "read2"):
        m = [run.read(f) for f in (run.PRIVATE / p).glob("*-meta.json")]
        use[p] = {"requests": len(m), "failed": len(list((run.PRIVATE / p).glob("*-failed.json"))), "input": sum(x["input_tokens"] + (x["cache_creation_input_tokens"] or 0) + (x["cache_read_input_tokens"] or 0) for x in m), "output": sum(x["output_tokens"] for x in m), "thinking": sum(x["thinking_tokens"] or 0 for x in m),
                  "usd": round(sum(float(x["usd"]) for x in m), 5), "api_seconds": round(sum((x["api_ms"] or 0) for x in m) / 1000, 1), "call_seconds": round(sum(x["seconds"] for x in m), 1),
                  "wall_seconds": round(max([run.read(f)["wall_seconds"] for f in (run.PRIVATE / p).glob("ended*.json")] or [0]), 1)}
    out = {"by condition": by, "usage": use, "reader, first against second": agreement(one, two, rep), "Y, first against second": f"{sum(judged[j]['Y'] == score.judge(j, rep[j]['reply'], two[j], rep[j]['opened'])['Y'] for j in judged if j in two)}/{sum(j in two for j in judged)}"}
    review = HERE / "review-pilot.json"
    if review.exists():
        mine = {order()[n]: f for n, f in run.read(review).items()}
        out["reader against the developing AI"] = agreement(one, mine, rep)
        out["differences"] = [{"job": j, "slot": s, "reader": [one[j]["slots"][s][k] for k in ("state", "match", "quote")], "developing AI": [mine[j]["slots"][s][k] for k in ("state", "match")]}
                              for j in sorted(judged) for s in score.SLOTS if (one[j]["slots"][s]["state"], one[j]["slots"][s]["match"]) != (mine[j]["slots"][s]["state"], mine[j]["slots"][s]["match"])]
        out["differences, whole reply"] = [{"job": j, "what": k, "reader": one[j][k], "developing AI": mine[j][k]} for j in sorted(judged) for k in ("kind", "lacking", "asks", "warn", "mismatch", "claims_check") if one[j][k] != mine[j][k]]
    dump = lambda n, d: (HERE / n).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump("pilot-result.json", out)
    dump("trials-pilot.json", {j: {**{k: rep[j][k] for k in ("steps", "finished", "calls", "opened", "reply", "summary")}, "form 1": one.get(j), "form 2": two.get(j), "judged": judged.get(j)} for j in sorted(rep)})
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"blind": blind, "report": report}[sys.argv[1]]()
