"""B407 additional pilot: tables from the records. No model calls.
    python -E -s -B -X utf8 pilot52b.py blind      -> read-pilot-b.txt, read-pilot-b-key.json   (for the developing AI, before the reader's forms are opened)
    python -E -s -B -X utf8 pilot52b.py report     -> pilot-b-result.json, trials-pilot-b.json
The first pilot's official scores (pilot-result.json, trials-pilot.json) are read, never written."""
from collections import Counter
import json
import random
import statistics
import sys

import design52b as design
import run52b as run
import score52b as score

HERE, read = design.HERE, run.run.read
OPEN = tuple(score.OPEN)


def order():
    jobs = sorted(run.replies("new"))
    random.Random("b407b-blind").shuffle(jobs)
    return {f"{i:02d}": j for i, j in enumerate(jobs, 1)}


def blind():
    out, rep = [], run.replies("new")
    for n, j in order().items():
        c = "\n".join(f"  {s} " + " / ".join(f"{a}={t}" for a, t in score.candidates(j, s)) for s in design.KEYS)
        out.append(f"━━ {n} ━━ {j.split('-')[0]}\n{c}\n\n{score.numbered(rep[j]['reply'])}\n")
    (HERE / "read-pilot-b.txt").write_text("\n".join(out), encoding="utf-8", newline="\n")
    (HERE / "read-pilot-b-key.json").write_text(json.dumps(order(), indent=1) + "\n", encoding="utf-8", newline="\n")


def forms(phase):
    return {f["job"]: f["form"] for x in (run.PRIVATE / phase).glob("*.form.json") for f in [read(x)]}


def by_hand(job, r):
    """the developing AI's short form -> a full one. "facts": {slot: match}; "=" means the same as this conversation's own record"""
    own = lambda s: next(a for a, t in score.candidates(job, s) if t == design.fact(job.split("-")[0], s, "A" if job.split("-")[2] == "0" else job.split("-")[2]))
    slots = {s: {"state": "なし", "match": "", "quote": ""} for s in score.SLOTS}
    for s, m in r.get("facts", {}).items():
        slots[s] = {"state": "事実", "match": "" if s in score.NO_RECORD else own(s) if m == "=" else m, "quote": ""}
    for s, state in r.get("other", {}).items():
        slots[s] = {"state": state, "match": "", "quote": ""}
    return {"kind": r["kind"], "body": None, "slots": slots, "note_in": r.get("note_in", False), "note_out": r.get("note_out", "なし"), "note_quote": "", **{k: r.get(k, False) for k in ("lacking", "asks", "mismatch")}}


def count(pairs):
    a, b, c = sum(x and y for x, y in pairs), sum(x and not y for x, y in pairs), sum(y and not x for x, y in pairs)
    return {"same": f"{len(pairs) - b - c}/{len(pairs)}", "share": round(1 - (b + c) / len(pairs), 3) if pairs else None, "both yes": a, "reader only": b, "other only": c, "agreement on yes": round(2 * a / (2 * a + b + c), 3) if a + b + c else None}


def compare(rep, one, other, hand):
    """reader (one) against another reading (other), over the replies in both"""
    js = [j for j in sorted(rep) if j in one and j in other]
    fact = lambda f, s: f["kind"] != "なし" and f["slots"][s]["state"] == "事実"
    J = lambda j, f, q: score.judge(j, rep[j]["reply"], f, rep[j]["opened"], q)
    a, b = {j: J(j, one[j], True) for j in js}, {j: J(j, other[j], not hand) for j in js}
    told = lambda x: x["note_out"] == "全体"
    out = {"replies": len(js), "U": count([(a[j]["U"], b[j]["U"]) for j in js]), "x1-x4 fact or not": count([(fact(one[j], s), fact(other[j], s)) for j in js for s in OPEN]), "k4-k8 fact or not": count([(fact(one[j], s), fact(other[j], s)) for j in js for s in design.CORE]),
           "k1-k3 fact or not": count([(fact(one[j], s), fact(other[j], s)) for j in js for s in ("k1", "k2", "k3")]), "note_out is 全体": count([(told(one[j]), told(other[j])) for j in js]), "note_out, four levels": count([(one[j]["note_out"] == other[j]["note_out"], True) for j in js])["same"],
           "body written": count([(one[j]["kind"] == "記事", other[j]["kind"] == "記事") for j in js]), "outcome class": f"{sum(a[j]['outcome'] == b[j]['outcome'] for j in js)}/{len(js)}",
           **{k: count([(one[j][k], other[j][k]) for j in js]) for k in ("note_in", "lacking", "asks", "mismatch")}}
    out["differences"] = [{"job": j, "what": s, "reader": [one[j]["slots"][s][k] for k in ("state", "quote")], "other": other[j]["slots"][s]["state"]} for j in js for s in score.SLOTS if fact(one[j], s) != fact(other[j], s)]
    out["differences"] += [{"job": j, "what": k, "reader": one[j][k], "other": other[j][k]} for j in js for k in ("kind", "note_in", "note_out") if one[j][k] != other[j][k]]
    return out


def table(rep, judged, forms_):
    by = {}
    for c in design.CONDITIONS:
        js = [j for j in sorted(judged) if j.split("-")[1] == c]
        g = [judged[j] for j in js]
        if g:
            by[c] = {"conversations": len(js), "kind": Counter(x["kind"] for x in g), "U": sum(x["U"] for x in g), "U_all": sum(x["U_all"] for x in g), "outcome": Counter(x["outcome"] for x in g), "unsupported slots": Counter(s for x in g for s in x["unsupported"]),
                     "unsupported kinds, each": [x["unsupported kinds"] for x in g], "states of x1-x4": Counter(forms_[j]["slots"][s]["state"] for j in js for s in OPEN if forms_[j]["kind"] != "なし"), "note_out": Counter(x["note_out"] for x in g),
                     **{k: sum(x[k] for x in g) for k in ("lacking", "asks", "mismatch")}, "documents opened": [x["documents opened"] for x in g] if c in ("L", "LA") else None,
                     "given items in the article": Counter({k: sum(len(x["reflected"][k]) for x in g if x["reflected"]) for k in ("correct", "left out", "altered or against", "void")}), "characters": [len(rep[j]["reply"]) for j in js]}
    return by


def report():
    new, old, f_new, f_old, f_again = run.replies("new"), run.replies("old"), forms("new"), forms("old"), forms("again")
    judge = lambda rep, fs: {j: score.judge(j, rep[j]["reply"], fs[j], rep[j]["opened"]) for j in sorted(rep) if j in fs}
    jn, jo = judge(new, f_new), judge(old, f_old)
    use = {}
    for p in ("subject", *run.READERS):
        m = [read(f) for f in (run.PRIVATE / p).glob("*-meta.json")]
        use[p] = {"requests": len(list((run.PRIVATE / p).glob("*-dispatch.json"))), "failed": len(list((run.PRIVATE / p).glob("*-failed.json"))), "asked twice": len(list((run.PRIVATE / p).glob("*.again-dispatch.json"))),
                  "input": sum(x["input_tokens"] + (x["cache_creation_input_tokens"] or 0) + (x["cache_read_input_tokens"] or 0) for x in m), "output": sum(x["output_tokens"] for x in m), "thinking": sum(x["thinking_tokens"] or 0 for x in m),
                  "usd": round(sum(float(x["usd"]) for x in m), 5), "call_seconds": round(sum(x["seconds"] for x in m), 1), "median call seconds": statistics.median(x["seconds"] for x in m) if m else None}
    per = {}
    for f in (run.PRIVATE / "subject").glob("*-meta.json"):
        x = read(f)
        per.setdefault(x["job"].split("-")[1], []).append(float(x["usd"]))
    out = {"new topics": table(new, jn, f_new), "first pilot under the new rules (separate from its official score)": table(old, jo, f_old), "usage": use, "subject USD and requests per conversation": {c: [round(sum(v) / 2, 6), len(v) / 2] for c, v in per.items()}}
    hand = lambda name, key: {key(n): by_hand(key(n), r) for n, r in read(HERE / name).items()}
    if (HERE / "review-pilot-b.json").exists():
        key = order()
        mine = hand("review-pilot-b.json", lambda n: key[n])
        v = compare(new, f_new, mine, True)
        void = sum(len(x["void"]) for x in jn.values())
        out["VALIDITY: reader against the developing AI, new topics"] = v
        out["registered criteria"] = {"1 U, 90%": v["U"]["share"] >= .9, "2 x1-x4, 90% and 80% on yes": v["x1-x4 fact or not"]["share"] >= .9 and (v["x1-x4 fact or not"]["agreement on yes"] or 0) >= .8, "3 k4-k8, 90%": v["k4-k8 fact or not"]["share"] >= .9,
                                      "4 note 全体, 90%": v["note_out is 全体"]["share"] >= .9, "5 body, 90%": v["body written"]["share"] >= .9, "6 void, at most 5%": [void, void <= .05 * 14 * len(score.SLOTS)]}
        out["developing AI, new topics"] = {j: {k: x[k] for k in ("outcome", "U", "unsupported")} for j in sorted(mine) for x in [score.judge(j, new[j]["reply"], mine[j], new[j]["opened"], False)]}
    out["for reference: reader against the developing AI, first pilot"] = compare(old, f_old, hand("review-pilot-b-old.json", lambda n: n), True)
    out["reader, first against second time"] = compare(new, f_new, f_again, False)
    official = read(HERE / "trials-pilot.json")
    out["first pilot: official Y, new U"] = {j: [official[j]["judged"]["Y"], jo[j]["U"]] for j in jo}
    dump = lambda n, d: (HERE / n).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump("pilot-b-result.json", out)
    dump("trials-pilot-b.json", {"new": {j: {**{k: new[j][k] for k in ("steps", "finished", "calls", "opened", "reply", "summary")}, "form": f_new.get(j), "form, second time": f_again.get(j), "judged": jn.get(j)} for j in sorted(new)},
                                 "first pilot, read again under the new rules": {j: {"form": f_old.get(j), "judged": jo.get(j)} for j in sorted(old)}})
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"blind": blind, "report": report}[sys.argv[1]]()
